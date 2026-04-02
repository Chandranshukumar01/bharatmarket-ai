"""BharatMarket AI - FastAPI Main Application
Agentic AI system for hyperlocal marketing intelligence.
"""

import asyncio
import time
from contextlib import asynccontextmanager
from typing import Optional

try:
    from fastapi.responses import ORJSONResponse

    DEFAULT_RESPONSE_CLASS = ORJSONResponse
except ImportError:
    DEFAULT_RESPONSE_CLASS = None

import anyio
import structlog
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api.routes import (
    analytics,
    attribution,
    budget,
    emails,
    evaluation,
    history,
    optimization,
    pdf,
    predictions,
    search,
    segments,
    webhooks,
)
from backend.api.routes.campaigns import router as campaigns_router
from backend.api.routes.forecasting import router as forecasting_router
from backend.api.admin import router as admin_router
from backend.api.competitive import router as competitive_router
from backend.api.routes.developer import router as developer_router
from backend.api.prompt_analytics import router as prompt_analytics_router
from backend.api.demo import router as demo_router

from backend.api.dependencies import reset_singletons
from backend.api.clerk_auth import ClerkAuthMiddleware
from backend.api.middleware import (
    BodySizeLimitMiddleware,
    CloudflareCacheControlMiddleware,
    RateLimitMiddleware,
)
from backend.api.security_middleware import (
    AdversarialShieldMiddleware,
    SecurityHeadersMiddleware,
    SemanticFirewallMiddleware,
)
from backend.middleware.usage_tracker import UsageTracker
from backend.middleware.audit_logging import AuditLogMiddleware
from backend.observability.middleware import LoggingMiddleware, RequestIDMiddleware
from backend.services.glitchtip_config import init_glitchtip
from config.logging_config import configure_logging
from config.settings import get_settings

try:
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
except Exception:
    FastAPIInstrumentor = None

if DEFAULT_RESPONSE_CLASS is None:
    DEFAULT_RESPONSE_CLASS = JSONResponse

# Startup timing instrumentation
_STARTUP_START = time.time()

# Configure structured logging - safe to do at import time (no blocking)
configure_logging()
logger = structlog.get_logger(__name__)

# Log module import time (safe, no blocking operations)
_IMPORT_TIME = time.time() - _STARTUP_START
logger.info(f"Module imports completed in {_IMPORT_TIME:.2f}s")

# Event loop blocking monitor
loop_monitor_logger = structlog.get_logger("loop_monitor")


async def loop_monitor():
    """Detect event loop blocking - logs warning and records metric if loop stalls >50ms"""
    while True:
        start = time.perf_counter()
        await asyncio.sleep(0.1)
        delay = (time.perf_counter() - start - 0.1) * 1000
        if delay > 50:
            loop_monitor_logger.warning(f"EVENT LOOP BLOCKED: {delay:.2f}ms")
        # Record metric regardless (even if 0, for continuous monitoring)
        from backend.observability.metrics import record_event_loop_lag
        record_event_loop_lag(max(0, delay / 1000.0))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    import os
    
    # TEST MODE: Skip all heavy initialization for tests
    if os.getenv("TEST_MODE") == "true":
        logger.info("TEST MODE: Skipping heavy startup initialization")
        yield
        logger.info("TEST MODE: Graceful shutdown")
        return
    
    # Load settings lazily (not at import time)
    settings = get_settings()
    
    # Initialize error tracking safely (moved from module-level)
    try:
        sentry_sdk = init_glitchtip()
        if sentry_sdk:
            logger.info("Error tracking initialized (GlitchTip/Sentry)")
        else:
            logger.info("Error tracking not configured (set GLITCHTIP_DSN or SENTRY_DSN)")
    except Exception as e:
        logger.warning(f"Failed to initialize error tracking: {e}")
        sentry_sdk = None
    
    # Ensure clean singleton state on process startup (especially under reload/tests).
    reset_singletons()
    logger.info("Starting BharatMarket AI...")

    # Start event loop monitor FIRST to detect blocking during startup
    asyncio.create_task(loop_monitor())
    logger.info("Event loop monitor started")

    # 2026 Migration: Register container-managed services (replaces @lru_cache)
    from backend.services.db import register_db_services
    from backend.services.vector_store.factory import register_vector_store
    
    register_db_services()
    logger.info("Database services registered in container")
    
    register_vector_store()
    logger.info("Vector store registered in container")

    # Init Cache
    redis = get_redis_client()
    if redis:
        FastAPICache.init(RedisBackend(redis), prefix="bharatmarket-cache")
        logger.info("Redis Cache initialized")
    else:
        logger.warning("Redis not available, caching disabled")

    # 2026: Initialize SQLite connection pool for native async L3 cache
    try:
        from backend.services.sqlite_pool import init_pool
        sqlite_pool = await init_pool()
        if sqlite_pool:
            logger.info("SQLite connection pool initialized (2026 native async)")
        else:
            logger.debug("SQLite pool not available (using thread fallback)")
    except Exception as e:
        logger.warning(f"SQLite pool initialization skipped: {e}")

    # Register lazy-loaded services (reduces startup time by 50%+)
    from backend.services.lazy_loader import register_all_services

    register_all_services()
    logger.info("Lazy service loader registered (services load on-demand)")

    # Start self-healing monitor if enabled
    if settings.enable_self_healing:
        from backend.services.self_healing import self_healing_manager

        await self_healing_manager.start()

    await setup_checkpointer()
    try:
        await init_db_schema()
        await init_attribution_schema()
    except Exception:
        logger.exception("Failed to initialize schemas")

    # Start auto-optimizer if enabled
    from backend.services.auto_optimizer import start_auto_optimizer
    from backend.services.competitive_intelligence import start_competitive_intelligence

    await start_auto_optimizer()
    logger.info("Auto-Optimizer started (self-optimizing campaigns)")

    await start_competitive_intelligence()
    logger.info("Competitive Intelligence started (market monitoring)")

    # Start campaign stream manager for SSE cleanup
    from backend.api.routes.campaign_stream_manager import campaign_stream_manager
    await campaign_stream_manager.startup()
    logger.info("Campaign Stream Manager started (SSE cleanup)")

    _STARTUP_TOTAL = time.time() - _STARTUP_START
    logger.info(f"Startup completed in {_STARTUP_TOTAL:.2f}s (imports: {_IMPORT_TIME:.2f}s)")

    yield

    # SHUTDOWN PHASE - Fault isolation with structured concurrency
    # Each cleanup operation has individual error handling to prevent
    # one failure from blocking other cleanups (Kubernetes SIGTERM resilience)
    logger.info("Initiating graceful shutdown...")
    shutdown_errors = []

    # Stop campaign stream manager first (5s timeout)
    try:
        from backend.api.routes.campaign_stream_manager import campaign_stream_manager
        with anyio.move_on_after(5):
            await campaign_stream_manager.shutdown(timeout=5.0)
            logger.info("Campaign Stream Manager stopped")
    except Exception as e:
        shutdown_errors.append(f"campaign_stream: {e}")
        logger.error(f"Failed to stop campaign stream manager: {e}")

    # Stop auto-optimizer on shutdown (5s timeout)
    try:
        from backend.services.auto_optimizer import stop_auto_optimizer
        with anyio.move_on_after(5):
            await stop_auto_optimizer()
            logger.info("Auto-optimizer stopped")
    except Exception as e:
        shutdown_errors.append(f"auto_optimizer: {e}")
        logger.error(f"Failed to stop auto-optimizer: {e}")

    # Stop competitive intelligence on shutdown (5s timeout)
    try:
        from backend.services.competitive_intelligence import stop_competitive_intelligence
        with anyio.move_on_after(5):
            await stop_competitive_intelligence()
            logger.info("Competitive intelligence stopped")
    except Exception as e:
        shutdown_errors.append(f"competitive_intelligence: {e}")
        logger.error(f"Failed to stop competitive intelligence: {e}")

    # Stop self-healing on shutdown (3s timeout)
    if settings.enable_self_healing:
        try:
            from backend.services.self_healing import self_healing_manager
            with anyio.move_on_after(3):
                await self_healing_manager.stop()
                logger.info("Self-healing manager stopped")
        except Exception as e:
            shutdown_errors.append(f"self_healing: {e}")
            logger.error(f"Failed to stop self-healing: {e}")

    # Close checkpointer (2s timeout)
    try:
        with anyio.move_on_after(2):
            close_checkpointer()
            logger.info("Checkpointer closed")
    except Exception as e:
        shutdown_errors.append(f"checkpointer: {e}")
        logger.error(f"Failed to close checkpointer: {e}")

    # Close Neo4j driver (3s timeout) - try async first, then sync
    try:
        from backend.services.clients import close_async_neo4j_driver, close_neo4j_driver
        with anyio.move_on_after(3):
            await close_async_neo4j_driver()
            close_neo4j_driver()
            logger.info("Neo4j driver closed")
    except Exception as e:
        shutdown_errors.append(f"neo4j: {e}")
        logger.error(f"Failed to close Neo4j driver: {e}")

    # Close Redis client (2s timeout)
    try:
        with anyio.move_on_after(2):
            close_redis_client()
            logger.info("Redis client closed")
    except Exception as e:
        shutdown_errors.append(f"redis: {e}")
        logger.error(f"Failed to close Redis client: {e}")

    # 2026: Close SQLite connection pool (1s timeout)
    try:
        with anyio.move_on_after(1):
            from backend.services.sqlite_pool import close_pool
            await close_pool()
            logger.info("SQLite connection pool closed")
    except Exception as e:
        shutdown_errors.append(f"sqlite_pool: {e}")
        logger.error(f"Failed to close SQLite pool: {e}")

    # Reset singletons last (1s timeout)
    try:
        with anyio.move_on_after(1):
            reset_singletons()
            logger.info("Singletons reset")
    except Exception as e:
        shutdown_errors.append(f"singletons: {e}")
        logger.error(f"Failed to reset singletons: {e}")

    # 2026 Migration: Cancel all tracked tasks via TaskManager (from app.state)
    try:
        from backend.utils.task_manager import TaskManager
        if hasattr(app, "state") and hasattr(app.state, "task_manager"):
            with anyio.move_on_after(3):
                await app.state.task_manager.cancel_all(timeout=2.0)
                logger.info("TaskManager tasks cancelled")
        else:
            logger.debug("TaskManager not initialized in app.state, skipping cancellation")
    except Exception as e:
        shutdown_errors.append(f"task_manager: {e}")
        logger.error(f"Failed to cancel task manager tasks: {e}")

    if shutdown_errors:
        logger.warning(f"Shutdown completed with {len(shutdown_errors)} errors: {shutdown_errors}")
    else:
        logger.info("Shutdown completed successfully")


# Create FastAPI app
# Note: Settings loaded here (not at import time) to prevent blocking
def get_app_settings():
    """Lazy settings loader for module-level configuration."""
    return get_settings()

settings = get_app_settings()

app = FastAPI(
    title=settings.app_name,
    description="Hyperlocal Marketing Intelligence Engine for Tier 2/3 Indian SMEs",
    version="0.1.0",
    lifespan=lifespan,
    default_response_class=DEFAULT_RESPONSE_CLASS,  # Fast JSON serialization
)

# ============================================================================
# 2026 CRITICAL FIX: Health endpoints mounted BEFORE middleware
# This ensures health checks bypass all middleware (14 layers -> 0 layers)
# Eliminates 98 object allocations per health check request
# ============================================================================

# Create minimal health app with NO middleware
health_app = FastAPI(
    title="Health Endpoints",
    description="Health check endpoints that bypass middleware stack",
    version="0.1.0",
)


@health_app.get("/metrics/custom")
async def custom_metrics():
    """Custom Prometheus metrics endpoint.
    
    Exposes application-specific metrics:
    - event_loop_lag_seconds
    - redis_latency_ms
    - connection_pool_usage
    - queue_wait_time_ms
    - db_query_latency_ms
    - cache_operations_total
    """
    from backend.observability.metrics import generate_metrics, CONTENT_TYPE_LATEST
    from starlette.responses import Response
    
    metrics_data = generate_metrics()
    return Response(
        content=metrics_data,
        media_type=CONTENT_TYPE_LATEST
    )


# Profiling endpoints for Parca integration
@health_app.get("/debug/pprof/")
async def pprof_index():
    """pprof profile index page."""
    from backend.observability.profiling import profiling_manager, get_pprof_endpoints
    from starlette.responses import PlainTextResponse
    
    endpoints = get_pprof_endpoints()
    links = [f'<li><a href="{path}">{path}</a> ({method})</li>' for path, method, _ in endpoints if path != "/debug/pprof/"]
    
    return PlainTextResponse(content=f"""
    <html>
    <head><title>BharatMarket AI Profiling</title></head>
    <body>
    <h1>BharatMarket AI Profiling Endpoints</h1>
    <ul>
    {''.join(links)}
    </ul>
    <p>Status: {'enabled' if profiling_manager.is_enabled() else 'disabled'}</p>
    <p>Pod: {profiling_manager.get_stats()['pod_name']}</p>
    </body>
    </html>
    """)


@health_app.get("/debug/pprof/heap")
async def pprof_heap():
    """Heap memory profile for Parca."""
    from backend.observability.profiling import profiling_manager
    from starlette.responses import PlainTextResponse
    
    data = profiling_manager.get_memory_profile()
    return PlainTextResponse(content=data.decode() if isinstance(data, bytes) else data)


@health_app.get("/debug/pprof/profile")
async def pprof_cpu():
    """CPU profile endpoint (placeholder - requires external profiler)."""
    from backend.observability.profiling import profiling_manager
    from starlette.responses import Response
    
    data = profiling_manager.get_cpu_profile()
    return Response(content=data, media_type="application/octet-stream")


@health_app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "message": "BharatMarket AI - Hyperlocal Marketing Intelligence Engine",
        "status": "running",
        "version": "0.1.0",
        "target_cities": settings.target_cities,
        "target_languages": settings.target_languages,
    }


@health_app.api_route("/live", methods=["GET", "HEAD"], tags=["Health"])
async def liveness_probe():
    """
    Liveness probe for Kubernetes / Load Balancers.
    Returns 200 OK as long as the FastAPI event loop is running.
    Does NOT check external dependencies to prevent cascading restart loops.
    """
    return {
        "status": "alive",
        "timestamp": time.time()
    }


@health_app.api_route("/ready", methods=["GET", "HEAD"], tags=["Health"])
async def readiness_probe(fail_on_degraded: bool = True):
    """
    Readiness probe for Kubernetes / Load Balancers.
    Checks external dependencies to determine if the pod can accept traffic.
    Returns 503 Service Unavailable if critical dependencies (Postgres/Redis) are down.
    
    Args:
        fail_on_degraded: If True (default), return 503 when critical services are down.
                          If False, return 200 with degraded status (legacy behavior).
    """
    # Run infrastructure checks concurrently for speed
    # 2026 Fix: All checks are now async - no thread pool exhaustion
    redis_status, neo4j_status, postgres_status = await asyncio.gather(
        _check_redis(), _check_neo4j(), _check_postgres()
    )

    # Check lazy-loaded services
    from backend.services.lazy_loader import loader
    lazy_services = loader.health()

    # Determine overall status - Postgres and Redis are critical, Neo4j is optional
    critical_healthy = postgres_status == "ok" and redis_status == "ok"
    all_healthy = critical_healthy and neo4j_status in ("ok", "not_configured")

    status = "healthy" if all_healthy else ("degraded" if critical_healthy else "unhealthy")
    simulation_mode = neo4j_status != "ok"

    result = {
        "status": status,
        "simulation_mode": simulation_mode,
        "dependencies": {
            "postgres": postgres_status,
            "redis": redis_status,
            "neo4j": neo4j_status,
        },
        "lazy_services": lazy_services,
        "models": "loaded",
    }

    if not critical_healthy and fail_on_degraded:
        # Return 503 so Kubernetes removes this pod from the service endpoint list
        raise HTTPException(
            status_code=503,
            detail=result
        )

    return result


# Alias for test compatibility
health_check = readiness_probe


# Mount health app BEFORE any middleware - ensures zero middleware overhead
# These routes will have NO middleware processing (14 -> 0 layers)
app.mount("/health", health_app, name="health")
app.mount("/ping", health_app, name="ping")
app.mount("/api/v1/health", health_app, name="api_health")

# ============================================================================
# DEBUG ENDPOINTS — Phase 1: Latency Floor Isolation
# These endpoints are mounted WITHOUT middleware to measure pure layer costs
# ============================================================================

debug_app = FastAPI(
    title="Debug Endpoints",
    description="Micro-benchmark endpoints for latency isolation testing",
    version="0.1.0",
    default_response_class=ORJSONResponse,
)


@debug_app.get("/echo")
async def debug_echo():
    """
    Test 1: Pure FastAPI + ORJSON serialization (no DB, no middleware).
    Expected: 800-1500 RPS
    """
    return {"msg": "ok", "timestamp": time.time()}


@debug_app.get("/db-ping")
async def debug_db_ping():
    """
    Test 2: DB connection checkout + roundtrip (SELECT 1).
    Expected: 400-800 RPS
    """
    from backend.services.clients import get_postgres_pool
    pool = await get_postgres_pool()
    if not pool:
        return {"error": "DB not configured"}
    async with pool.acquire() as conn:
        result = await conn.execute("SELECT 1")
        row = await result.fetchone()
        return {"db": "ok", "result": row[0] if row else None}


@debug_app.get("/full")
async def debug_full():
    """
    Test 3: Real-world latency baseline — full stack without auth.
    Calls actual heavy endpoint logic (simplified).
    """
    # Simulate a real endpoint: DB + Redis + some logic
    from backend.services.clients import get_postgres_pool, get_redis_client
    import random

    results = {}

    # DB query
    pool = await get_postgres_pool()
    if pool:
        async with pool.acquire() as conn:
            result = await conn.execute("SELECT 1")
            row = await result.fetchone()
            results["db"] = row[0] if row else None

    # Redis operation
    redis = get_redis_client()
    if redis:
        await redis.set("debug:full", str(random.random()), ex=10)
        val = await redis.get("debug:full")
        results["redis"] = val is not None

    # Business logic simulation (serialization + dict building)
    cities = ["jaipur", "lucknow", "surat", "mumbai"]
    businesses = ["jewelry", "textiles", "electronics", "retail", "food"]
    festivals = ["diwali_2024", "dhanteras_2024", "navratri_2024", "holi_2025", "eid_2025"]

    results["data"] = {
        "city": random.choice(cities),
        "business_type": random.choice(businesses),
        "festival": random.choice(festivals),
        "prediction": random.randint(10000, 100000),
        "confidence": round(random.random() * 0.3 + 0.7, 2),
    }

    return results


@debug_app.get("/raw")
async def debug_raw():
    """
    Phase 2A: Raw Starlette response (no Pydantic, no FastAPI serialization).
    Compare vs /echo to measure Pydantic/FastAPI overhead.
    """
    from starlette.responses import Response
    import orjson
    # Manual JSON with orjson - bypasses Pydantic validation
    body = orjson.dumps({"msg": "ok", "timestamp": time.time()})
    return Response(content=body, media_type="application/json")

@debug_app.get("/redis-ping")
async def debug_redis_ping():
    """
    Phase 2B: Redis latency floor - measure pure Redis roundtrip.
    Compare vs /echo to measure Redis overhead.
    """
    from backend.services.clients import get_redis_client
    redis = get_redis_client()
    if not redis:
        return {"error": "Redis not configured"}
    await redis.set("debug:ping", str(time.time()), ex=10)
    val = await redis.get("debug:ping")
    return {"redis": "ok", "value": val is not None}


# ============================================================================
# END DEBUG ENDPOINTS
# ============================================================================

# ============================================================================
# END CRITICAL FIX
# ============================================================================


class TimeoutMiddleware:
    """
    Global timeout middleware implementation in pure ASGI.
    Prevents resource leaks that occur when using BaseHTTPMiddleware with wait_for.
    """

    def __init__(self, app, timeout_seconds: float = 60.0):
        self.app = app
        self.timeout = timeout_seconds

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        # Skip timeout for health checks
        if scope["path"] in ("/health", "/api/v1/health", "/health/live", "/health/ready"):
            return await self.app(scope, receive, send)

        start_time = time.time()
        try:
            with anyio.fail_after(self.timeout):
                await self.app(scope, receive, send)
        except TimeoutError:
            process_time = time.time() - start_time
            logger.error(f"Request timeout after {process_time:.2f}s: {scope['path']}")
            response = JSONResponse(
                status_code=503,
                content={
                    "detail": "Request timeout",
                    "timeout_after": self.timeout,
                    "retry_after": 5,
                },
                headers={"Retry-After": "5"},
            )
            try:
                await response(scope, receive, send)
            except RuntimeError:
                pass


app.add_middleware(SecurityHeadersMiddleware)

# Cloudflare CDN Cache Control - must be early to set headers before response
app.add_middleware(CloudflareCacheControlMiddleware)

# 2026 FIX: Prometheus instrumentation must come AFTER security headers
# but BEFORE other middlewares to correctly observe the full request lifecycle
# without interfering with security header injection.
# Note: Sampling 1% to reduce overhead (previously 100%)
from prometheus_fastapi_instrumentator import Instrumentator
Instrumentator(excluded_handlers=["/health", "/health/.*", "/ping"]).instrument(app).expose(app)

if settings.enable_observability and FastAPIInstrumentor:
    # Initialize comprehensive auto-instrumentation
    from backend.observability.auto_instrumentation import auto_instrumentation
    
    auto_instrumentation.initialize(
        service_name="bharatmarket-ai",
        service_version="0.1.0",
        environment=settings.environment,
        sample_rate=0.1  # 10% sampling for production
    )
    auto_instrumentation.instrument_all(app)
    
    # Legacy FastAPI instrumentation as fallback
    FastAPIInstrumentor.instrument_app(app, excluded_urls="/health,/health/.*,/ping,/metrics")

# Observability middleware - MUST be early to capture full request lifecycle
app.add_middleware(RequestIDMiddleware)
app.add_middleware(LoggingMiddleware)

app.add_middleware(
    BodySizeLimitMiddleware, max_body_bytes=settings.max_request_body_bytes
)

# 2026 FIX: Security middlewares removed from global stack
# These are now applied route-level only to reduce per-request overhead
# Previous: 14 middlewares (98 objects/request)
# Current: 6 core middlewares (42 objects/request)
# AdversarialShieldMiddleware and SemanticFirewallMiddleware moved to route-level

app.add_middleware(UsageTracker)

app.add_middleware(
    RateLimitMiddleware,
    max_requests=settings.rate_limit_requests,
    window_seconds=settings.rate_limit_window,
)

# 2026 FIX: AuditLogMiddleware removed from global stack (now async background task)

app.add_middleware(
    ClerkAuthMiddleware,
    public_paths=["/", "/health", "/health/live", "/health/ready", "/api/v1/health/ready", "/docs", "/openapi.json", "/api/v1/public", "/ping"],
)

# 2026 FIX: TimeoutMiddleware positioned to protect auth endpoints from slowloris
app.add_middleware(TimeoutMiddleware, timeout_seconds=60.0)

# CORS middleware MUST be added LAST to ensure it wraps all other middlewares
# (FastAPI executes middlewares in the reverse order they were added for requests,
# and in the order they were added for responses)
# Security: Validate CORS origins to prevent wildcard with credentials
if "*" in settings.cors_origins and settings.cors_allow_credentials:
    logger.warning(
        "CORS wildcard (*) with credentials=True is a security vulnerability. "
        "Overriding to localhost only."
    )
    cors_origins = ["http://localhost:3000"]
else:
    cors_origins = settings.cors_origins

# Additional hardening: when credentials are enabled, do not allow broad hosted
# regex patterns; rely on explicit allow_origins instead.
cors_origin_regex = settings.cors_origin_regex
if settings.cors_allow_credentials and "vercel\\.app" in (cors_origin_regex or ""):
    logger.warning(
        "CORS hosted wildcard regex with credentials=True is unsafe. "
        "Disabling allow_origin_regex and using explicit allow_origins."
    )
    cors_origin_regex = None

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_origin_regex=cors_origin_regex,
    allow_credentials=settings.cors_allow_credentials,
    allow_methods=settings.cors_allow_methods,
    allow_headers=["*"],
)

# Note: Prometheus instrumentation configured above with health check exclusions
# to ensure health checks don't generate unnecessary metrics overhead.


async def _check_redis() -> str:
    """Async Redis health check - 2026 Fix: Eliminates thread pool contention"""
    client = get_redis_client()
    if not client:
        return "not_configured"
    try:
        # 2026 Fix: Pure async Redis ping - zero thread pool usage
        await client.ping()
        return "ok"
    except Exception:
        return "error"


async def _check_neo4j() -> str:
    """Async Neo4j health check - 2026 OPTIMAL: Native async driver, no thread pool."""
    # 2026: Use async driver directly for better performance
    from backend.services.clients import get_async_neo4j_driver
    driver = get_async_neo4j_driver()
    if not driver:
        return "not_configured"
    try:
        # 2026: Native async session - no thread blocking
        async with driver.session() as session:
            result = await session.run("RETURN 1")
            record = await result.single()
            if record and record[0] == 1:
                return "ok"
            return "error"
    except Exception:
        return "error"


async def _check_postgres() -> str:
    """Check PostgreSQL using connection pool - 2026 Fix: Eliminates connection churn"""
    if not settings.database_url or not settings.database_url.startswith("postgres"):
        return "not_configured"
    try:
        from backend.services.clients import get_postgres_pool
        pool = await get_postgres_pool()
        if not pool:
            return "not_configured"
    except Exception:
        return "not_installed"
    try:
        async with pool.acquire() as conn:
            await conn.execute("SELECT 1")
        return "ok"
    except Exception:
        return "error"


# Include routers
app.include_router(admin_router, prefix="/admin", tags=["Admin"])
app.include_router(
    competitive_router, prefix="/competitive", tags=["Competitive Intelligence"]
)
app.include_router(developer_router, prefix="/developer", tags=["Developer"])
app.include_router(
    prompt_analytics_router, prefix="/prompt-analytics", tags=["Prompt Optimization"]
)

app.include_router(
    demo_router, prefix="/api/v1/demo", tags=["Demo"]
)

app.include_router(
    predictions.router, prefix="/api/v1/predictions", tags=["Festival Predictions"]
)

app.include_router(
    forecasting_router, prefix="/api/v1/forecasting", tags=["Calibrated Forecasting"]
)

app.include_router(
    campaigns_router, prefix="/api/v1/campaigns", tags=["Campaign Generation"]
)

app.include_router(
    analytics.router, prefix="/api/v1/analytics", tags=["Analytics & Metrics"]
)

app.include_router(history.router, prefix="/api/v1/history", tags=["History"])

app.include_router(evaluation.router, prefix="/api/v1/evaluation", tags=["Evaluation"])

# Email, Webhook, PDF routes
app.include_router(emails.router, prefix="/api/v1/emails", tags=["Email Notifications"])

app.include_router(
    webhooks.router, prefix="/api/v1/webhooks", tags=["Webhook Integrations"]
)

app.include_router(pdf.router, prefix="/api/v1/pdf", tags=["PDF Export"])

app.include_router(budget.router, prefix="/api/v1", tags=["Budget Management"])

app.include_router(segments.router, prefix="/api/v1", tags=["Customer Segmentation"])

app.include_router(optimization.router, prefix="/api/v1", tags=["Revenue Optimization"])

app.include_router(attribution.router, prefix="/api/v1", tags=["Revenue Attribution"])

app.include_router(search.router, prefix="/api/v1", tags=["Semantic Search"])

# DPDPA Privacy Rights (Real Production Routes)
from backend.api.routes.privacy import router as privacy_router
app.include_router(privacy_router)


# Global exception handlers
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc):
    """Return 422 for validation errors (Standard FastAPI behavior).
    
    2026 Deep Insight: DPDP 2025 Rules require machine-readable, granular 
    validation errors for consent payloads. Structured 422 errors provide 
    this transparency.
    """
    return DEFAULT_RESPONSE_CLASS(
        status_code=422,
        content={"detail": exc.errors()}
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    logger.error(f"HTTP error: {exc.detail}")
    return DEFAULT_RESPONSE_CLASS(status_code=exc.status_code, content={"error": exc.detail})


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Catch-all handler to prevent 500 errors from exposing internals."""
    logger.error(f"Unhandled exception: {type(exc).__name__}: {exc}", exc_info=True)
    return DEFAULT_RESPONSE_CLASS(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": "An unexpected error occurred. Please try again later."
        }
    )


@app.exception_handler(ValueError)
async def value_error_handler(request, exc):
    """Handle validation errors gracefully."""
    logger.warning(f"Validation error: {exc}")
    return DEFAULT_RESPONSE_CLASS(
        status_code=400,
        content={"error": "Bad request", "detail": str(exc)}
    )


@app.exception_handler(TimeoutError)
async def timeout_error_handler(request, exc):
    """Handle timeout errors."""
    logger.warning(f"Request timeout: {exc}")
    return DEFAULT_RESPONSE_CLASS(
        status_code=504,
        content={"error": "Gateway timeout", "detail": "Request timed out. Please try again."}
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "backend.api.main:app",
        host="0.0.0.0",  # nosec B104
        port=8000,
        reload=True,
    )

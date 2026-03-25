"""BharatMarket AI - FastAPI Main Application
Agentic AI system for hyperlocal marketing intelligence.
"""

import asyncio
import time
from contextlib import asynccontextmanager

try:
    from fastapi.responses import ORJSONResponse

    DEFAULT_RESPONSE_CLASS = ORJSONResponse
except ImportError:
    DEFAULT_RESPONSE_CLASS = None

import anyio
import structlog
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi_cache import FastAPICache
from fastapi_cache.backends.redis import RedisBackend
from prometheus_fastapi_instrumentator import Instrumentator
# from starlette.middleware.base import BaseHTTPMiddleware (Removed for Phase 2 bypass)

from backend.api.clerk_auth import ClerkAuthMiddleware
from backend.api.dependencies import reset_singletons
from backend.api.middleware import BodySizeLimitMiddleware, RateLimitMiddleware
from backend.api.security_middleware import SecurityHeadersMiddleware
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
# from backend.api import admin (Removed for Phase 2 bypass)
from backend.api.routes.developer import router as developer_router
from backend.api.prompt_analytics import router as prompt_analytics_router
from backend.api.demo import router as demo_router
from backend.middleware.usage_tracker import UsageTracker
from backend.middleware.audit_logging import AuditLogMiddleware
from backend.models.langgraph_workflow import close_checkpointer, setup_checkpointer
from backend.services.clients import (
    close_neo4j_driver,
    close_redis_client,
    get_neo4j_driver,
    get_redis_client,
)
from backend.services.graph_attribution import init_attribution_schema
from backend.services.persistence import init_db_schema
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

# Configure structured logging
configure_logging()
logger = structlog.get_logger(__name__)

# Log module import time
_IMPORT_TIME = time.time() - _STARTUP_START
logger.info(f"Module imports completed in {_IMPORT_TIME:.2f}s")

settings = get_settings()

# Initialize error tracking (GlitchTip or Sentry)
sentry_sdk = init_glitchtip()
if sentry_sdk:
    logger.info("Error tracking initialized (GlitchTip/Sentry)")
else:
    logger.info("Error tracking not configured (set GLITCHTIP_DSN or SENTRY_DSN)")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Ensure clean singleton state on process startup (especially under reload/tests).
    reset_singletons()
    logger.info("Starting BharatMarket AI...")

    # Init Cache
    redis = get_redis_client()
    if redis:
        FastAPICache.init(RedisBackend(redis), prefix="bharatmarket-cache")
        logger.info("Redis Cache initialized")
    else:
        logger.warning("Redis not available, caching disabled")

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

    _STARTUP_TOTAL = time.time() - _STARTUP_START
    logger.info(f"Startup completed in {_STARTUP_TOTAL:.2f}s (imports: {_IMPORT_TIME:.2f}s)")

    yield

    # SHUTDOWN PHASE - Fault isolation with structured concurrency
    # Each cleanup operation has individual error handling to prevent
    # one failure from blocking other cleanups (Kubernetes SIGTERM resilience)
    logger.info("Initiating graceful shutdown...")
    shutdown_errors = []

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

    # Reset singletons last (1s timeout)
    try:
        with anyio.move_on_after(1):
            reset_singletons()
            logger.info("Singletons reset")
    except Exception as e:
        shutdown_errors.append(f"singletons: {e}")
        logger.error(f"Failed to reset singletons: {e}")

    if shutdown_errors:
        logger.warning(f"Shutdown completed with {len(shutdown_errors)} errors: {shutdown_errors}")
    else:
        logger.info("Shutdown completed successfully")


# Create FastAPI app
app = FastAPI(
    title=settings.app_name,
    description="Hyperlocal Marketing Intelligence Engine for Tier 2/3 Indian SMEs",
    version="0.1.0",
    lifespan=lifespan,
    default_response_class=DEFAULT_RESPONSE_CLASS,  # Fast JSON serialization
)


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
        if scope["path"] in ("/health", "/api/v1/health"):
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

app.add_middleware(
    BodySizeLimitMiddleware, max_body_bytes=settings.max_request_body_bytes
)

from backend.api.security_middleware import AdversarialShieldMiddleware, SemanticFirewallMiddleware
app.add_middleware(AdversarialShieldMiddleware)
app.add_middleware(SemanticFirewallMiddleware)

app.add_middleware(TimeoutMiddleware, timeout_seconds=60.0)

app.add_middleware(UsageTracker)

app.add_middleware(
    RateLimitMiddleware,
    max_requests=settings.rate_limit_requests,
    window_seconds=settings.rate_limit_window,
)

app.add_middleware(
    ClerkAuthMiddleware,
    public_paths=["/", "/health", "/docs", "/openapi.json", "/api/v1/public"],
)

app.add_middleware(AuditLogMiddleware)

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

# Instrument Prometheus
Instrumentator().instrument(app).expose(app)

if settings.enable_observability and FastAPIInstrumentor:
    FastAPIInstrumentor.instrument_app(app)


def _check_redis() -> str:
    client = get_redis_client()
    if not client:
        return "not_configured"
    try:
        client.ping()
        return "ok"
    except Exception:
        return "error"


def _check_neo4j() -> str:
    driver = get_neo4j_driver()
    if not driver:
        return "not_configured"
    try:
        with driver.session() as session:
            session.run("RETURN 1").single()
        return "ok"
    except Exception:
        return "error"


async def _check_postgres() -> str:
    if not settings.database_url or not settings.database_url.startswith("postgres"):
        return "not_configured"
    try:
        import asyncpg  # type: ignore
    except Exception:
        return "not_installed"
    try:
        conn = await asyncpg.connect(dsn=settings.database_url, timeout=2)
        await conn.close()
        return "ok"
    except Exception:
        return "error"


@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "message": "BharatMarket AI - Hyperlocal Marketing Intelligence Engine",
        "status": "running",
        "version": "0.1.0",
        "target_cities": settings.target_cities,
        "target_languages": settings.target_languages,
    }


@app.get("/ping", include_in_schema=False)
async def ping():
    """Lightweight ping endpoint for keepalive checks."""
    return {"status": "ok", "ts": time.time()}


@app.api_route("/health/live", methods=["GET", "HEAD"], tags=["Health"])
async def liveness_probe():
    """
    Liveness probe for Kubernetes / Load Balancers.
    Returns 200 OK as long as the FastAPI event loop is running.
    Does NOT check external dependencies (DB, Redis) to prevent cascading restart loops.
    """
    return {
        "status": "alive",
        "timestamp": time.time()
    }


@app.api_route("/health/ready", methods=["GET", "HEAD"], tags=["Health"])
@app.api_route("/health", methods=["GET", "HEAD"], tags=["Health"], include_in_schema=False)  # Legacy support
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
    redis_task = anyio.to_thread.run_sync(_check_redis)
    neo4j_task = anyio.to_thread.run_sync(_check_neo4j)
    
    redis_status, neo4j_status, postgres_status = await asyncio.gather(
        redis_task, neo4j_task, _check_postgres()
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
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    logger.error(f"HTTP error: {exc.detail}")
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Catch-all handler to prevent 500 errors from exposing internals."""
    logger.error(f"Unhandled exception: {type(exc).__name__}: {exc}", exc_info=True)
    return JSONResponse(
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
    return JSONResponse(
        status_code=400,
        content={"error": "Bad request", "detail": str(exc)}
    )


@app.exception_handler(TimeoutError)
async def timeout_error_handler(request, exc):
    """Handle timeout errors."""
    logger.warning(f"Request timeout: {exc}")
    return JSONResponse(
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

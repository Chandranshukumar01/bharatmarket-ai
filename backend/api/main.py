"""
BharatMarket AI - FastAPI Main Application
Agentic AI system for hyperlocal marketing intelligence
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import logging
import anyio

from prometheus_fastapi_instrumentator import Instrumentator
from fastapi_cache import FastAPICache
from fastapi_cache.backends.redis import RedisBackend
from starlette.responses import Response

from config.settings import get_settings
from backend.api.middleware import APIKeyMiddleware, BodySizeLimitMiddleware, RateLimitMiddleware
from backend.api.clerk_auth import ClerkAuthMiddleware
from backend.models.langgraph_workflow import close_checkpointer, setup_checkpointer
from backend.services.clients import close_neo4j_driver, close_redis_client, get_neo4j_driver, get_redis_client
from backend.api.routes import predictions, campaigns, analytics, history, evaluation
from backend.services.persistence import init_db_schema

try:
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
except Exception:
    FastAPIInstrumentor = None

# Configure logging
from config.logging_config import configure_logging
import structlog

# Configure structured logging
configure_logging()
logger = structlog.get_logger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    logger.info("🚀 Starting BharatMarket AI...")
    
    # Init Cache
    redis = get_redis_client()
    if redis:
        FastAPICache.init(RedisBackend(redis), prefix="bharatmarket-cache")
        logger.info("✅ Redis Cache initialized")
    else:
        logger.warning("⚠️ Redis not available, caching disabled")

    await setup_checkpointer()
    try:
        await init_db_schema()
    except Exception:
        logger.exception("Failed to initialize Postgres schema")
    
    yield
    
    close_checkpointer()
    close_neo4j_driver()
    close_redis_client()
    logger.info("👋 Shutting down BharatMarket AI...")


# Create FastAPI app
app = FastAPI(
    title=settings.app_name,
    description="Hyperlocal Marketing Intelligence Engine for Tier 2/3 Indian SMEs",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(BodySizeLimitMiddleware, max_body_bytes=settings.max_request_body_bytes)
app.add_middleware(ClerkAuthMiddleware, public_paths=["/", "/health", "/docs", "/openapi.json", "/api/v1/public"])
app.add_middleware(
    RateLimitMiddleware,
    max_requests=settings.rate_limit_requests,
    window_seconds=settings.rate_limit_window,
)

# CORS middleware MUST be added LAST to ensure it wraps all other middlewares
# (FastAPI executes middlewares in the reverse order they were added for requests, 
# and in the order they were added for responses)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=settings.cors_origin_regex,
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
    """Health check endpoint"""
    return {
        "message": "BharatMarket AI - Hyperlocal Marketing Intelligence Engine",
        "status": "running",
        "version": "0.1.0",
        "target_cities": settings.target_cities,
        "target_languages": settings.target_languages,
    }


@app.get("/health")
@app.get("/api/v1/health")
async def health_check():
    """Detailed health check"""
    redis_status = await anyio.to_thread.run_sync(_check_redis)
    neo4j_status = await anyio.to_thread.run_sync(_check_neo4j)
    postgres_status = await _check_postgres()
    
    # Simulation mode is active if Neo4j is not available
    simulation_mode = neo4j_status != "ok"
    
    return {
        "status": "healthy",
        "simulation_mode": simulation_mode,
        "dependencies": {
            "postgres": postgres_status,
            "redis": redis_status,
            "neo4j": neo4j_status,
        },
        "models": "loaded",
    }


# Include routers
app.include_router(
    predictions.router,
    prefix="/api/v1/predictions",
    tags=["Festival Predictions"]
)

app.include_router(
    campaigns.router,
    prefix="/api/v1/campaigns",
    tags=["Campaign Generation"]
)

app.include_router(
    analytics.router,
    prefix="/api/v1/analytics",
    tags=["Analytics & Metrics"]
)

app.include_router(
    history.router,
    prefix="/api/v1/history",
    tags=["History"]
)

app.include_router(
    evaluation.router,
    prefix="/api/v1/evaluation",
    tags=["Evaluation"]
)


# Global exception handler
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    logger.error(f"HTTP error: {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail}
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.api.main:app",
except Exception:
    FastAPIInstrumentor = None

# Configure logging
from config.logging_config import configure_logging
import structlog

# Configure structured logging
configure_logging()
logger = structlog.get_logger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    logger.info("🚀 Starting BharatMarket AI...")
    
    # Init Cache
    redis = get_redis_client()
    if redis:
        FastAPICache.init(RedisBackend(redis), prefix="bharatmarket-cache")
        logger.info("✅ Redis Cache initialized")
    else:
        logger.warning("⚠️ Redis not available, caching disabled")

    await setup_checkpointer()
    try:
        await init_db_schema()
    except Exception:
        logger.exception("Failed to initialize Postgres schema")
    
    yield
    
    close_checkpointer()
    close_neo4j_driver()
    close_redis_client()
    logger.info("👋 Shutting down BharatMarket AI...")


# Create FastAPI app
app = FastAPI(
    title=settings.app_name,
    description="Hyperlocal Marketing Intelligence Engine for Tier 2/3 Indian SMEs",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(BodySizeLimitMiddleware, max_body_bytes=settings.max_request_body_bytes)
app.add_middleware(ClerkAuthMiddleware, public_paths=["/", "/health", "/docs", "/openapi.json", "/api/v1/public"])
app.add_middleware(
    RateLimitMiddleware,
    max_requests=settings.rate_limit_requests,
    window_seconds=settings.rate_limit_window,
)

# CORS middleware MUST be added LAST to ensure it wraps all other middlewares
# (FastAPI executes middlewares in the reverse order they were added for requests, 
# and in the order they were added for responses)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=settings.cors_origin_regex,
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
    """Health check endpoint"""
    return {
        "message": "BharatMarket AI - Hyperlocal Marketing Intelligence Engine",
        "status": "running",
        "version": "0.1.0",
        "target_cities": settings.target_cities,
        "target_languages": settings.target_languages,
    }


@app.get("/health")
@app.get("/api/v1/health")
async def health_check():
    """Detailed health check"""
    redis_status = await anyio.to_thread.run_sync(_check_redis)
    neo4j_status = await anyio.to_thread.run_sync(_check_neo4j)
    postgres_status = await _check_postgres()
    
    # Simulation mode is active if Neo4j is not available
    simulation_mode = neo4j_status != "ok"
    
    return {
        "status": "healthy",
        "simulation_mode": simulation_mode,
        "dependencies": {
            "postgres": postgres_status,
            "redis": redis_status,
            "neo4j": neo4j_status,
        },
        "models": "loaded",
    }


# Include routers
app.include_router(
    predictions.router,
    prefix="/api/v1/predictions",
    tags=["Festival Predictions"]
)

app.include_router(
    campaigns.router,
    prefix="/api/v1/campaigns",
    tags=["Campaign Generation"]
)

app.include_router(
    analytics.router,
    prefix="/api/v1/analytics",
    tags=["Analytics & Metrics"]
)

app.include_router(
    history.router,
    prefix="/api/v1/history",
    tags=["History"]
)

app.include_router(
    evaluation.router,
    prefix="/api/v1/evaluation",
    tags=["Evaluation"]
)


# Global exception handler
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    logger.error(f"HTTP error: {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail}
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.api.main:app",
        host="0.0.0.0",  # nosec B104
        port=8000,
        reload=True
    )
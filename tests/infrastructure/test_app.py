"""Minimal test app for golden path tests.

This creates a minimal FastAPI app without all the middleware and startup hooks
that can cause hangs in tests.
"""
import os

# Set TEST_MODE before any imports
os.environ["TEST_MODE"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from backend.api.routes.campaigns.generate import router as campaigns_router
from backend.db.session_unified import get_db_session
from backend.domain.validators import ValidationError


def create_test_app():
    """Create minimal FastAPI app for testing.
    
    Avoids:
    - Full middleware stack
    - Sentry initialization
    - Observability hooks
    - Startup/shutdown lifespan events
    """
    app = FastAPI(
        title="BharatMarket AI Test",
        version="test",
    )
    
    # Only include the campaigns router for golden path tests
    # Match production mounting: /api/v1/campaigns
    app.include_router(campaigns_router, prefix="/api/v1/campaigns")
    
    # Simple health check
    @app.get("/health")
    async def health():
        return {"status": "ok", "mode": "test"}
    
    # Exception handlers (mirroring main app behavior)
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request, exc):
        return JSONResponse(
            status_code=422,
            content={"detail": exc.errors()}
        )
    
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request, exc):
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail}
        )
    
    @app.exception_handler(ValidationError)
    async def validation_error_handler(request, exc):
        return JSONResponse(
            status_code=400,
            content={"error": "Bad request", "detail": str(exc)}
        )
    
    @app.exception_handler(ValueError)
    async def value_error_handler(request, exc):
        return JSONResponse(
            status_code=400,
            content={"error": "Bad request", "detail": str(exc)}
        )
    
    return app


# Create the test app instance
test_app = create_test_app()

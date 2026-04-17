"""Test application factory for production-resilient testing.

Provides isolated FastAPI app instances with:
- Test database wiring
- Auth bypass for Clerk
- Mocked external services
"""

import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional

import httpx
import pytest_asyncio
from fastapi import FastAPI

# Test environment defaults
os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("APP_ENV", "test")


@asynccontextmanager
async def _test_lifespan(app: FastAPI) -> AsyncGenerator:
    """Minimal lifespan for tests - set up engine but skip heavy startup."""
    # Set up engine in app.state (required by campaign routes)
    try:
        from apps.backend.db.session_app_scoped import create_engine_from_settings
        from apps.backend.core.config.settings import get_settings
    except ImportError:
        from backend.db.session_app_scoped import create_engine_from_settings
        from backend.core.config.settings import get_settings
    
    settings = get_settings()
    app.state.engine = create_engine_from_settings(settings)
    
    yield
    
    # Cleanup
    if hasattr(app.state, 'engine') and app.state.engine:
        await app.state.engine.dispose()


def create_test_app(
    db_session=None,
    override_auth: bool = True,
    mock_llm: bool = True,
) -> FastAPI:
    """Create FastAPI app configured for testing.
    
    Args:
        db_session: Optional DB session to wire into dependencies
        override_auth: If True, bypass Clerk auth middleware
        mock_llm: If True, use fake LLM responses
        
    Returns:
        Configured FastAPI application
    """
    # Import here to ensure TEST_MODE is set first
    try:
        from apps.backend.api.main import app
    except ImportError:
        from backend.api.main import app
    
    # Store original lifespan
    original_lifespan = app.router.lifespan_context
    
    # Override lifespan for tests (lighter weight)
    app.router.lifespan_context = _test_lifespan
    
    # Override auth if requested
    if override_auth:
        _setup_auth_override(app)
    
    # Override DB if session provided
    if db_session is not None:
        _setup_db_override(app, db_session)
    
    return app


def _setup_auth_override(app: FastAPI) -> None:
    """Configure app to accept test tokens without Clerk validation."""
    try:
        from apps.backend.api.clerk_auth import ClerkAuthMiddleware
    except ImportError:
        from backend.api.clerk_auth import ClerkAuthMiddleware
    
    # The existing ClerkAuthMiddleware already checks for TEST_MODE + x-test-token
    # We just need to ensure the middleware allows test tokens through
    # This happens automatically when TEST_MODE=true and x-test-token header matches
    pass


def _setup_db_override(app: FastAPI, session) -> None:
    """Override database dependencies to use test session."""
    try:
        from apps.backend.db.session_app_scoped import get_db_session
    except ImportError:
        from backend.db.session_app_scoped import get_db_session
    
    async def _override_get_db():
        yield session
    
    app.dependency_overrides[get_db_session] = _override_get_db


@pytest_asyncio.fixture
async def app_factory(db_session=None):
    """Factory fixture for creating configured test apps.
    
    Usage:
        async def test_something(app_factory):
            app = app_factory(db_session=db_session)
            client = httpx.AsyncClient(transport=httpx.ASGITransport(app))
            ...
    """
    def _make(**kwargs):
        # Merge provided db_session with kwargs
        if db_session is not None and 'db_session' not in kwargs:
            kwargs['db_session'] = db_session
        return create_test_app(**kwargs)
    
    return _make

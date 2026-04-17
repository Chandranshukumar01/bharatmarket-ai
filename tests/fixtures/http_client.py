"""HTTP client fixtures.

Provides async HTTP clients for API testing with proper dependency overrides.
"""
import os
import pytest
import pytest_asyncio
import httpx

# Import TEST_AUTH_TOKEN from conftest - must be available at module level
from tests.conftest import TEST_AUTH_TOKEN


@pytest_asyncio.fixture
async def async_client():
    """Async HTTP client for testing FastAPI endpoints.
    
    2026 Fix: Uses httpx.AsyncClient with ASGIApp transport instead of
    sync TestClient. This eliminates event loop conflicts with pytest-asyncio.
    """
    from backend.api.main import app
    from backend.db.session_app_scoped import create_engine_from_settings
    from backend.core.config.settings import get_settings
    
    # 2026 Fix: Ensure engine is available in app state even if lifespan hasn't run
    if not hasattr(app, "state") or app.state is None:
        from starlette.datastructures import State
        app.state = State()
        
    if not hasattr(app.state, "engine") or app.state.engine is None:
        settings = get_settings()
        app.state.engine = create_engine_from_settings(settings)

    old_mode = os.environ.get("TEST_MODE")
    old_token = os.environ.get("TEST_AUTH_TOKEN")
    os.environ["TEST_MODE"] = "true"
    os.environ["TEST_AUTH_TOKEN"] = TEST_AUTH_TOKEN
    
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
            headers={"x-test-token": TEST_AUTH_TOKEN}
        ) as client:
            yield client
    finally:
        if old_mode is None:
            os.environ.pop("TEST_MODE", None)
        else:
            os.environ["TEST_MODE"] = old_mode
        
        if old_token is None:
            os.environ.pop("TEST_AUTH_TOKEN", None)
        else:
            os.environ["TEST_AUTH_TOKEN"] = old_token


@pytest_asyncio.fixture
async def client_with_mocks(async_client, fake_chroma_store, fake_llm):
    """Async test client with all external dependencies mocked.
    
    2026 Fix: Uses async_client instead of sync client for compatibility
    with pytest-asyncio strict mode.
    """
    from backend.api.dependencies import get_vector_store, get_search_service
    from backend.services.search_service import SemanticSearchService
    
    mock_search_service = SemanticSearchService(
        vector_store=fake_chroma_store,
        embedding_service=fake_llm
    )
    
    from backend.api.main import app
    
    original_overrides = app.dependency_overrides.copy()
    
    app.dependency_overrides[get_vector_store] = lambda: fake_chroma_store
    app.dependency_overrides[get_search_service] = lambda: mock_search_service
    
    yield async_client
    
    app.dependency_overrides = original_overrides


@pytest_asyncio.fixture
async def client_with_fake_llm(async_client, fake_llm):
    """Async test client with LLM service mocked."""
    yield async_client


@pytest_asyncio.fixture
async def client(async_client):
    """Alias for async_client to meet protocol standards."""
    yield async_client


@pytest_asyncio.fixture
async def bypass_auth():
    """Bypass ClerkAuthMiddleware globally for a test.
    
    Standardized tool to inject 'user_id' into ASGI scope state.
    """
    from backend.api.clerk_auth import ClerkAuthMiddleware
    _original_call = ClerkAuthMiddleware.__call__
    
    async def bypass_call(self, scope, receive, send):
        if scope["type"] == "http":
            if "state" not in scope:
                scope["state"] = {}
            scope["state"]["user_id"] = "user_123"
            scope["state"]["user_email"] = "test@example.com"
        return await self.app(scope, receive, send)
    
    ClerkAuthMiddleware.__call__ = bypass_call
    yield
    ClerkAuthMiddleware.__call__ = _original_call

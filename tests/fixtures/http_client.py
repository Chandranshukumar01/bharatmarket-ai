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
    
    old_mode = os.environ.get("TEST_MODE")
    old_token = os.environ.get("TEST_AUTH_TOKEN")
    os.environ["TEST_MODE"] = "true"
    os.environ["TEST_AUTH_TOKEN"] = TEST_AUTH_TOKEN
    
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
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
    
    original_overrides = async_client.app.dependency_overrides.copy()
    
    async_client.app.dependency_overrides[get_vector_store] = lambda: fake_chroma_store
    async_client.app.dependency_overrides[get_search_service] = lambda: mock_search_service
    
    yield async_client
    
    async_client.app.dependency_overrides = original_overrides


@pytest_asyncio.fixture
async def client_with_fake_llm(async_client, fake_llm):
    """Async test client with LLM service mocked."""
    yield async_client

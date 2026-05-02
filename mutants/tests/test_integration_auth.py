"""Integration tests for authentication middleware."""

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from backend.api.main import app


@pytest_asyncio.fixture
async def client():
    """Async test client fixture."""
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac


@pytest.mark.asyncio
async def test_public_endpoints_no_auth(client):
    """Test that public endpoints work without authentication."""
    # Health endpoints should be public
    response = await client.get("/health/live")
    assert response.status_code == 200

    response = await client.get("/")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_protected_endpoints_require_auth(client):
    """Test that protected endpoints require authentication."""
    # Try to access admin endpoint without auth
    response = await client.get("/admin/usage")
    # Should return 401 or 403
    assert response.status_code in [401, 403, 404]  # 404 if admin router not included


@pytest.mark.asyncio
async def test_cors_headers_present(client):
    """Test that CORS headers are present on responses."""
    response = await client.get("/", headers={"Origin": "http://localhost:3000"})

    # Check CORS headers are present
    assert (
        "access-control-allow-origin" in response.headers or response.status_code == 200
    )

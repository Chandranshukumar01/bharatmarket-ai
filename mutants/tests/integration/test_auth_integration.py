"""Integration tests for auth against real production app.

Uses: @deep-thinker, @security-audit, @industrial-grade
"""
import pytest
import pytest_asyncio
import httpx
from httpx import ASGITransport


@pytest_asyncio.fixture
async def real_app_client(monkeypatch):
    """Test client using REAL production app with TEST_MODE disabled by default."""
    from backend.api.main import app
    from tests.conftest import TEST_AUTH_TOKEN
    
    # Default: disable test mode for security testing
    monkeypatch.setenv("TEST_MODE", "false")
    monkeypatch.setenv("APP_ENV", "testing")
    
    async with httpx.AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver"
    ) as client:
        yield client


def test_real_app_has_auth_middleware():
    """Verify ClerkAuthMiddleware is registered in production app."""
    from backend.api.main import app
    
    middleware_names = [
        m.cls.__name__ if hasattr(m.cls, '__name__') else str(m.cls)
        for m in app.user_middleware
    ]
    
    assert "ClerkAuthMiddleware" in middleware_names, \
        "ClerkAuthMiddleware not found in app middleware stack - auth bypass possible!"


@pytest.mark.asyncio
async def test_protected_route_401_without_auth(real_app_client):
    """Real protected route requires auth - returns 401 without credentials."""
    response = await real_app_client.get("/api/v1/campaigns/history")
    assert response.status_code == 401, \
        f"Expected 401, got {response.status_code}. Route may be unprotected!"
    assert response.json()["error"] == "Missing or invalid Authorization header"


@pytest.mark.asyncio
async def test_public_route_200_without_auth(real_app_client):
    """Public route accessible without auth."""
    response = await real_app_client.get("/health")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_protected_route_200_with_test_token(real_app_client, monkeypatch):
    """Test token bypass works when properly configured."""
    from tests.conftest import TEST_AUTH_TOKEN
    
    monkeypatch.setenv("TEST_MODE", "true")
    
    response = await real_app_client.get(
        "/api/v1/campaigns/history",
        headers={"x-test-token": TEST_AUTH_TOKEN}
    )
    # Should succeed with valid test token in test mode
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_protected_route_401_with_invalid_token(real_app_client):
    """Invalid JWT token rejected with 401."""
    response = await real_app_client.get(
        "/api/v1/campaigns/history",
        headers={"Authorization": "Bearer invalidtoken123"}
    )
    assert response.status_code == 401
    assert response.json()["error"] == "Invalid token"


@pytest.mark.asyncio
async def test_malformed_authorization_header(real_app_client):
    """Malformed headers rejected - missing token after 'Bearer '."""
    response = await real_app_client.get(
        "/api/v1/campaigns/history",
        headers={"Authorization": "Bearer"}  # missing token
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_empty_authorization_header(real_app_client):
    """Empty auth header treated as missing."""
    response = await real_app_client.get(
        "/api/v1/campaigns/history",
        headers={"Authorization": ""}
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_wrong_auth_scheme(real_app_client):
    """Basic auth scheme rejected - only Bearer supported."""
    response = await real_app_client.get(
        "/api/v1/campaigns/history",
        headers={"Authorization": "Basic dXNlcjpwYXNz"}
    )
    assert response.status_code == 401

import unittest.mock as mock

import pytest
from fastapi.testclient import TestClient

from apps.backend.api.clerk_auth import ClerkAuthMiddleware
from apps.backend.api.main import app


@pytest.fixture(autouse=True)
def bypass_auth_middleware():
    """Bypass ClerkAuthMiddleware by patching its __call__ method."""

    async def bypass_call(self, scope, receive, send):
        if scope["type"] == "http":
            if "state" not in scope:
                scope["state"] = {}
            scope["state"]["user_id"] = "user_123"
        return await self.app(scope, receive, send)

    original_call = ClerkAuthMiddleware.__call__
    ClerkAuthMiddleware.__call__ = bypass_call
    yield
    ClerkAuthMiddleware.__call__ = original_call


@pytest.fixture
def client():
    return TestClient(app)


def test_ping(client):
    """Test ping endpoint - maps to health_app root via mount."""
    # The /ping mount serves health_app root endpoint
    response = client.get("/ping")
    # Allow 200 or 307 redirect (both indicate health app is accessible)
    assert response.status_code in [200, 307, 308]
    if response.status_code == 200:
        # health_app root returns status: running
        assert response.json()["status"] == "running"


def test_liveness(client):
    """Test liveness probe."""
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "alive"


def test_readiness_healthy(client):
    """Test readiness probe with mocked healthy dependencies."""
    with (
        mock.patch("backend.api.main._check_redis", return_value="ok"),
        mock.patch("backend.api.main._check_neo4j", return_value="ok"),
        mock.patch("backend.api.main._check_postgres", return_value="ok"),
    ):
        response = client.get("/health/ready")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["dependencies"]["postgres"] == "ok"


def test_readiness_unhealthy(client):
    """Test readiness probe with critical failure (Postgres down)."""
    with (
        mock.patch("backend.api.main._check_redis", return_value="ok"),
        mock.patch("backend.api.main._check_neo4j", return_value="ok"),
        mock.patch("backend.api.main._check_postgres", return_value="error"),
    ):
        # Should return 503 as postgres is critical
        response = client.get("/health/ready")
        assert response.status_code == 503
        # HTTPException puts detail in 'detail' key
        assert response.json()["detail"]["status"] == "unhealthy"


def test_templates_endpoint(client):
    """Test campaign templates endpoint."""
    # Mock config loaders to avoid file IO dependencies
    # Also mock auth middleware to bypass auth
    from backend.api.clerk_auth import ClerkAuthMiddleware

    async def bypass_auth(self, scope, receive, send):
        return await self.app(scope, receive, send)

    with (
        mock.patch(
            "backend.api.routes.campaigns.templates.load_cities",
            return_value={"jaipur": {"region": "north"}},
        ),
        mock.patch(
            "backend.api.routes.campaigns.templates.load_festivals",
            return_value={"diwali": {"date": "2026-11-01"}},
        ),
        mock.patch.object(ClerkAuthMiddleware, "__call__", bypass_auth),
    ):
        response = client.get("/api/v1/campaigns/templates/jaipur/diwali")
        assert response.status_code == 200
        data = response.json()
        assert data["city"] == "jaipur"
        assert "templates" in data
        assert len(data["templates"]) > 0

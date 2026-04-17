"""Unit tests for DevOps Liveness and Readiness probes in main.py."""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, AsyncMock

from backend.api.main import app

client = TestClient(app)


def test_liveness_probe():
    """Test the Liveness probe (/health/live) which should always return 200 OK."""
    response = client.get("/health/live")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "alive"
    assert "timestamp" in data


@pytest.mark.asyncio
async def test_readiness_probe_healthy():
    """Test the Readiness probe when all critical dependencies are healthy."""

    with patch("backend.api.main._check_redis", return_value="ok"), patch(
        "backend.api.main._check_neo4j", return_value="ok"
    ), patch(
        "backend.api.main._check_postgres", new_callable=AsyncMock, return_value="ok"
    ):
        # TestClient creates a new event loop, but we can verify endpoint logically
        # Usually it's better to use httpx.AsyncClient for purely async route testing.
        import httpx

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as async_client:
            response = await async_client.get("/health/ready")
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "healthy"
            assert data["dependencies"]["postgres"] == "ok"


@pytest.mark.asyncio
async def test_readiness_probe_unhealthy():
    """Test the Readiness probe returns 503 when critical dependencies fail."""

    with patch("backend.api.main._check_redis", return_value="error"), patch(
        "backend.api.main._check_neo4j", return_value="ok"
    ), patch(
        "backend.api.main._check_postgres", new_callable=AsyncMock, return_value="error"
    ):
        import httpx

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as async_client:
            # By default fail_on_degraded = True on ready probe
            response = await async_client.get("/health/ready")

            # Since postgres/redis are critical, it should return 503 (Unhealthy)
            assert response.status_code == 503
            data = response.json()
            # HTTPException response format: {"error": <detail dict>}
            if "error" in data:
                detail = data["error"]
            elif "detail" in data:
                detail = data["detail"]
            else:
                detail = data
            assert detail["status"] == "unhealthy"
            assert detail["dependencies"]["postgres"] == "error"
            assert detail["dependencies"]["redis"] == "error"

import os
import pytest

# 2026 FIX: Use async_client fixture instead of sync TestClient
# This eliminates event loop conflicts with pytest-asyncio strict mode

def _headers():
    # Helper for headers if needed, though TEST_MODE should bypass auth
    api_key = os.getenv("API_KEY", "")
    return {"x-api-key": api_key} if api_key else {}



@pytest.mark.asyncio
async def test_root_ok(async_client):
    r = await async_client.get("/", headers=_headers())
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "running"


@pytest.mark.asyncio
async def test_health_ok(async_client):
    r = await async_client.get("/health", headers=_headers())
    # 200 is healthy, 503 is degraded (e.g. Postgres down)
    assert r.status_code in [200, 503]
    data = r.json()
    # Handle both response structures
    if "status" in data:
        assert data["status"] in ["healthy", "degraded", "unhealthy"]
    elif "detail" in data:
        assert data["detail"]["status"] in ["healthy", "degraded", "unhealthy"]


@pytest.mark.asyncio
async def test_metrics_ok(async_client):
    r = await async_client.get("/metrics", headers=_headers())
    assert r.status_code == 200





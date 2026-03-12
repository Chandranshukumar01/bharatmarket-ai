"""Unit tests for TimeoutMiddleware to verify timeout behavior."""

import pytest
import anyio
import asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.main import TimeoutMiddleware

# Set up test app
app = FastAPI()

app.add_middleware(TimeoutMiddleware, timeout_seconds=1.0)

@app.get("/fast")
async def fast_route():
    return {"status": "ok"}

@app.get("/slow")
async def slow_route():
    await asyncio.sleep(2.0)
    return {"status": "delayed"}

@app.get("/health")
async def health_route():
    await asyncio.sleep(2.0)
    return {"status": "health metrics timeout should be bypassed"}

# TestClient internally ignores true network timeouts, so we use anyio integration

def test_fast_route():
    client = TestClient(app)
    response = client.get("/fast")
    assert response.status_code == 200

@pytest.mark.anyio
async def test_slow_route():
    import httpx
    # With ASGITransport to bypass HTTP network but respect ASGI middlewares
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/slow")
        # Ensure it was caught by middleware
        assert response.status_code == 503
        data = response.json()
        assert "timeout_after" in data

@pytest.mark.anyio
async def test_health_route_bypasses_timeout():
    import httpx
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/health")
        assert response.status_code == 200

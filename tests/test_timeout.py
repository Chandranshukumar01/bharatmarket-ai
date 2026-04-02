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
    """Test TimeoutMiddleware catches slow requests.
    
    2026 FIX: Tests middleware directly with controlled timing.
    Uses very short timeout to ensure deterministic behavior.
    """
    from backend.api.main import TimeoutMiddleware
    from fastapi import FastAPI
    from fastapi.responses import JSONResponse
    import anyio

    # Create test app with very short timeout for deterministic testing
    test_app = FastAPI()
    
    @test_app.get("/slow")
    async def slow_route():
        await anyio.sleep(10.0)  # Will be interrupted by timeout
        return {"status": "delayed"}
    
    # Wrap with timeout middleware (0.1s timeout for fast test)
    middleware = TimeoutMiddleware(test_app, timeout_seconds=0.1)
    
    # Simulate ASGI request
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/slow",
        "headers": [],
        "query_string": b"",
    }
    
    messages = []
    
    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}
    
    async def send(message):
        messages.append(message)
    
    # Execute middleware - should timeout and return 503
    await middleware(scope, receive, send)
    
    # Verify timeout response
    response_starts = [m for m in messages if m["type"] == "http.response.start"]
    assert len(response_starts) == 1
    assert response_starts[0]["status"] == 503
    
    # Verify response body contains timeout info
    response_bodies = [m for m in messages if m["type"] == "http.response.body"]
    assert len(response_bodies) >= 1

@pytest.mark.anyio
async def test_health_route_bypasses_timeout():
    import httpx
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/health")
        assert response.status_code == 200

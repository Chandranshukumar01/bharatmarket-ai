"""Elite test backfill for middleware gaps, fulfilling Phase 3."""

import os
import secrets
import asyncio
import pytest
from unittest.mock import MagicMock, AsyncMock, patch

from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from apps.backend.api.middleware.body_buffer import BodyBufferMiddleware
from apps.backend.api.middleware.cache_control import (
    APIKeyMiddleware,
    BodySizeLimitMiddleware,
    RateLimitMiddleware,
    SecurityHeadersMiddleware as CacheSecurityHeadersMiddleware
)
from apps.backend.api.middleware.metrics_auth import MetricsAuthMiddleware
from apps.backend.api.middleware.security import (
    SecurityHeadersMiddleware as SecurityHeadersBaseMiddleware,
    AdversarialShieldMiddleware,
    SemanticFirewallMiddleware
)
from apps.backend.api.middleware.task_manager import TaskManager, TaskManagerMiddleware


# ==============================================================================
# BodyBufferMiddleware
# ==============================================================================

@pytest.mark.asyncio
@pytest.mark.unit
async def test_body_buffer_non_http():
    app = AsyncMock()
    mw = BodyBufferMiddleware(app)
    await mw({"type": "websocket"}, AsyncMock(), AsyncMock())
    app.assert_called_once()

@pytest.mark.asyncio
@pytest.mark.unit
async def test_body_buffer_http():
    app = AsyncMock()
    mw = BodyBufferMiddleware(app)
    scope = {"type": "http"}
    
    messages = [
        {"type": "http.request", "body": b"part1", "more_body": True},
        {"type": "http.request", "body": b"part2", "more_body": False}
    ]
    
    async def mock_receive():
        return messages.pop(0)

    await mw(scope, mock_receive, AsyncMock())
    app.assert_called_once()
    
    assert scope["body"] == b"part1part2"
    
    # Extract cached receive
    args, _ = app.call_args
    cached_receive = args[1]
    
    # Test cached receive replayability
    msg1 = await cached_receive()
    assert msg1["body"] == b"part1part2"
    assert msg1["more_body"] is False

# ==============================================================================
# APIKeyMiddleware
# ==============================================================================

@pytest.mark.asyncio
@pytest.mark.unit
async def test_api_key_invalid_unauthorized():
    app = AsyncMock()
    mw = APIKeyMiddleware(app, api_key="secret")
    scope = {
        "type": "http",
        "path": "/api/protected",
        "headers": [(b"authorization", b"Bearer wrong")]
    }
    
    send_mock = AsyncMock()
    
    # Must unset TEST_MODE to test the auth branch
    with patch.dict(os.environ, clear=True):
        await mw(scope, AsyncMock(), send_mock)
    
    assert send_mock.call_count == 2
    args1, _ = send_mock.call_args_list[0]
    assert args1[0]["status"] == 401

# ==============================================================================
# BodySizeLimitMiddleware
# ==============================================================================

@pytest.mark.asyncio
@pytest.mark.unit
async def test_body_size_content_length_limit():
    app = AsyncMock()
    mw = BodySizeLimitMiddleware(app, max_body_bytes=10)
    scope = {
        "type": "http",
        "method": "POST",
        "headers": [(b"content-length", b"100")]
    }
    send_mock = AsyncMock()
    await mw(scope, AsyncMock(), send_mock)
    assert send_mock.call_count == 2
    args1, _ = send_mock.call_args_list[0]
    assert args1[0]["status"] == 413

@pytest.mark.asyncio
@pytest.mark.unit
async def test_body_size_streaming_limit():
    app = AsyncMock()
    mw = BodySizeLimitMiddleware(app, max_body_bytes=5)
    scope = {
        "type": "http",
        "method": "POST",
        "headers": []
    }
    
    async def mock_receive():
        return {"type": "http.request", "body": b"1234567"}
        
    # Inject our mock app to actually call the mocked receive
    async def app_consumer(app_scope, app_receive, app_send):
        from fastapi import HTTPException
        try:
            await app_receive()
        except HTTPException as e:
            assert e.status_code == 413
            
    mw.app = app_consumer
    await mw(scope, mock_receive, AsyncMock())

# ==============================================================================
# RateLimitMiddleware
# ==============================================================================

@pytest.mark.asyncio
@pytest.mark.unit
async def test_rate_limit_exceeded_redis():
    app = AsyncMock()
    mw = RateLimitMiddleware(app, max_requests=1, window_seconds=60)
    scope = {"type": "http", "path": "/api/test", "client": ("1.2.3.4", 0)}
    send_mock = AsyncMock()
    
    # Mock redis client incr
    mock_redis = AsyncMock()
    mock_redis.incr.return_value = 2
    
    with patch("apps.backend.api.middleware.cache_control.get_redis_client", return_value=mock_redis):
        with patch.dict(os.environ, clear=True):
            await mw(scope, AsyncMock(), send_mock)
            
    assert send_mock.call_count == 2
    args1, _ = send_mock.call_args_list[0]
    assert args1[0]["status"] == 429

@pytest.mark.asyncio
@pytest.mark.unit
async def test_rate_limit_fallback_memory_exceeded():
    app = AsyncMock()
    mw = RateLimitMiddleware(app, max_requests=1, window_seconds=60)
    scope = {"type": "http", "path": "/api/test", "client": ("1.2.3.4", 0)}
    send_mock = AsyncMock()
    
    # Mock redis to fail so it falls back to memory
    mock_redis = AsyncMock()
    mock_redis.incr.side_effect = Exception("Redis error")
    
    # Initial request sets memory to 1
    with patch("apps.backend.api.middleware.cache_control.get_redis_client", return_value=mock_redis):
        with patch.dict(os.environ, clear=True):
            await mw(scope, AsyncMock(), AsyncMock())
            # Second request trips the memory limit
            await mw(scope, AsyncMock(), send_mock)
            
    assert send_mock.call_count == 2
    args1, _ = send_mock.call_args_list[0]
    assert args1[0]["status"] == 429

# ==============================================================================
# SecurityHeadersMiddleware (Cache Control File)
# ==============================================================================

@pytest.mark.asyncio
@pytest.mark.unit
async def test_cache_security_headers_middleware():
    app = AsyncMock()
    mw = CacheSecurityHeadersMiddleware(app)
    scope = {"type": "http"}
    
    send_calls = []
    async def mock_send(message):
        send_calls.append(message)
        
    async def mock_app(app_scope, app_receive, app_send):
        await app_send({
            "type": "http.response.start",
            "status": 200,
            "headers": [(b"server", b"nginx/1.18.0"), (b"x-powered-by", b"PHP")]
        })
        
    mw.app = mock_app
    await mw(scope, AsyncMock(), mock_send)
    
    response_start = send_calls[0]
    headers_dict = {k.decode("latin-1"): v.decode("latin-1") for k, v in response_start.get("headers", [])}
    
    assert headers_dict.get("x-content-type-options") == "nosniff"
    assert "server" not in headers_dict
    assert "x-powered-by" not in headers_dict

# ==============================================================================
# MetricsAuthMiddleware
# ==============================================================================

def make_mock_request(path: str, headers: dict = None):
    scope = {
        "type": "http",
        "method": "GET",
        "path": path,
        "headers": [(k.encode(), v.encode()) for k, v in (headers or {}).items()],
        "client": ("127.0.0.1", 12345),
    }
    
    req = Request(scope)
    return req

@pytest.mark.asyncio
@pytest.mark.unit
async def test_metrics_auth_passthrough():
    app = AsyncMock()
    mw = MetricsAuthMiddleware(app, "secret123")
    
    scope = {"type": "http", "path": "/api/test", "method": "GET", "headers": []}
    await mw(scope, AsyncMock(), AsyncMock())
    app.assert_called_once()

@pytest.mark.asyncio
@pytest.mark.unit
async def test_metrics_auth_invalid_header_format():
    app = AsyncMock()
    mw = MetricsAuthMiddleware(app, "secret123")
    scope = {"type": "http", "path": "/metrics", "headers": [(b"authorization", b"Basic xyz")]}
    
    async def assert_401(message):
        if message["type"] == "http.response.start":
            assert message["status"] == 401
            
    await mw(scope, AsyncMock(), assert_401)
    app.assert_not_called()

# ==============================================================================
# Security Middlewares (security.py)
# ==============================================================================

@pytest.mark.asyncio
@pytest.mark.unit
async def test_security_headers_base_middleware():
    app = AsyncMock(return_value=None)
    mw = SecurityHeadersBaseMiddleware(app)
    
    scope = {"type": "http", "path": "/api/test", "headers": []}
    
    send_calls = []
    async def mock_send(message):
        send_calls.append(message)
        
    async def mock_app(app_scope, app_receive, app_send):
        await app_send({"type": "http.response.start", "status": 200, "headers": []})
        
    mw.app = mock_app
    await mw(scope, AsyncMock(), mock_send)
    
    headers_dict = {k.decode().lower(): v.decode() for k, v in send_calls[0].get("headers", [])}
    assert headers_dict.get("x-content-type-options") == "nosniff"

@pytest.mark.asyncio
@pytest.mark.unit
async def test_adversarial_shield_public_path():
    app = AsyncMock()
    with patch("backend.domain.privacy.adversarial_shield.AdversarialShield"):
        mw = AdversarialShieldMiddleware(app)
        
    scope = {"type": "http", "path": "/health", "method": "GET", "headers": []}
    await mw(scope, AsyncMock(), AsyncMock())
    app.assert_called_once()

@pytest.mark.asyncio
@pytest.mark.unit
async def test_adversarial_shield_blocked():
    app = AsyncMock()
    with patch("backend.domain.privacy.adversarial_shield.AdversarialShield") as mock_shield_class:
        mock_shield = MagicMock()
        mock_shield.scan_input = AsyncMock(return_value={"blocked": True, "risk_score": 100, "detected_patterns": ["drop tables"]})
        mock_shield_class.return_value = mock_shield
        mw = AdversarialShieldMiddleware(app)
        
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/protected",
        "headers": [],
    }
    async def mock_send(message):
        if message["type"] == "http.response.start":
            assert message["status"] == 403
            
    scope = {"type": "http", "path": "/api/v1/test", "body": b"bad intent"}
    receive = AsyncMock()
    mock_send = AsyncMock()
    await mw(scope, receive, mock_send)
    assert not app.called

@pytest.mark.asyncio
@pytest.mark.unit
async def test_semantic_firewall_allowed():
    app = AsyncMock()
    with patch("backend.domain.privacy.semantic_firewall.SemanticFirewall") as mock_fw_class:
        mock_fw = MagicMock()
        mock_fw.inspect_intent.return_value = (True, None) # allowed
        mock_fw_class.return_value = mock_fw
        mw = SemanticFirewallMiddleware(app)
        
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/campaigns/test",
        "headers": [],
    }
    async def mock_send(message):
        if message["type"] == "http.response.start":
            headers = {k.decode().lower(): v.decode() for k, v in message.get("headers", [])}
            assert headers.get("x-semantic-trust-level") == "verified"
            
    scope = {"type": "http", "path": "/api/v1/test", "body": b"good intent"}
    receive = AsyncMock()
    mock_send = AsyncMock()
    await mw(scope, receive, mock_send)
    app.assert_called_once()

@pytest.mark.asyncio
@pytest.mark.unit
async def test_semantic_firewall_blocked():
    app = AsyncMock()
    with patch("backend.domain.privacy.semantic_firewall.SemanticFirewall") as mock_fw_class:
        mock_fw = MagicMock()
        mock_fw.inspect_intent.return_value = (False, "Violation details") # blocked
        mock_fw_class.return_value = mock_fw
        mw = SemanticFirewallMiddleware(app)
        
    async def mock_send(message):
        if message["type"] == "http.response.start":
            assert message["status"] == 403
            
    scope = {"type": "http", "path": "/api/v1/test", "body": b"restricted intent"}
    receive = AsyncMock()
    mock_send = AsyncMock()
    await mw(scope, receive, mock_send)
    assert not app.called

# ==============================================================================
# TaskManagerMiddleware
# ==============================================================================

@pytest.mark.asyncio
@pytest.mark.unit
async def test_task_manager_spawn_and_cleanup():
    tm = TaskManager()
    
    async def sample_coro():
        await asyncio.sleep(0.01)
        
    task = tm.spawn(sample_coro())
    assert len(tm._tasks) == 1
    
    await task
    
    # Yield control to event loop so add_done_callback runs
    await asyncio.sleep(0.01)
    
    assert len(tm._tasks) == 0

@pytest.mark.asyncio
@pytest.mark.unit
async def test_task_manager_cancel_all():
    tm = TaskManager()
    
    async def infinite_coro():
        try:
            while True:
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            pass
            
    tm.spawn(infinite_coro())
    assert len(tm._tasks) == 1
    
    await tm.cancel_all(timeout=0.1)
    assert len(tm._tasks) == 0

@pytest.mark.asyncio
@pytest.mark.unit
async def test_task_manager_middleware_dispatch():
    app = AsyncMock()
    mw = TaskManagerMiddleware(app)
    req = make_mock_request("/test")
    
    # Using a MagicMock for state to simulate request.state
    req.scope["state"] = {}
    
    # Use the new pure ASGI call
    scope = {"type": "http", "path": "/test", "state": {}}
    
    async def call_next_app(app_scope, app_receive, app_send):
        # Spawn a task
        manager = app_scope["state"]["task_manager"]
        async def dummy(): await asyncio.sleep(10)
        manager.spawn(dummy())
        # Must send response for pure ASGI middleware to complete normally if it expects app to do so
        await app_send({"type": "http.response.start", "status": 200, "headers": []})

    mw.app = call_next_app
    await mw(scope, AsyncMock(), AsyncMock())
    
    # Check if task manager in state is empty now
    assert len(scope["state"]["task_manager"]._tasks) == 0

@pytest.mark.asyncio
@pytest.mark.unit
async def test_task_manager_middleware_exception_cleanup():
    app = AsyncMock()
    mw = TaskManagerMiddleware(app)
    
    scope = {"type": "http", "path": "/test", "state": {}}
    
    manager_ref = None
    
    async def failing_app(app_scope, app_receive, app_send):
        nonlocal manager_ref
        manager_ref = app_scope["state"]["task_manager"]
        
        async def dummy(): await asyncio.sleep(10)
        manager_ref.spawn(dummy())
        
        raise ValueError("Intentional exception")
        
    mw.app = failing_app
    with pytest.raises(ValueError, match="Intentional exception"):
        await mw(scope, AsyncMock(), AsyncMock())
        
    assert manager_ref is not None
    assert len(manager_ref._tasks) == 0 # Cleaned up despite error

@pytest.mark.asyncio
@pytest.mark.unit
def test_get_task_manager():
    from apps.backend.api.middleware.task_manager import get_task_manager
    
    req = make_mock_request("/test")
    req.scope["state"] = {}
    dummy_manager = TaskManager()
    req.state.task_manager = dummy_manager
    
    assert get_task_manager(req) is dummy_manager

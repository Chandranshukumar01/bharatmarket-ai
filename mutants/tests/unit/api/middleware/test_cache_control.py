"""Tests for backend.api.middleware.cache_control module.

Tests for CloudflareCacheControlMiddleware and RateLimitMiddleware.
"""
import pytest
from unittest.mock import MagicMock, AsyncMock, patch


# ============================================================================
# Tests for CloudflareCacheControlMiddleware
# ============================================================================

@pytest.mark.unit
def test_cloudflare_cache_control_middleware_init():
    """Test CloudflareCacheControlMiddleware initialization."""
    from backend.api.middleware.cache_control import CloudflareCacheControlMiddleware
    
    app = MagicMock()
    middleware = CloudflareCacheControlMiddleware(app)
    
    assert middleware.app == app


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cloudflare_cache_control_middleware_non_http():
    """Test CloudflareCacheControlMiddleware passes through non-HTTP scopes."""
    from backend.api.middleware.cache_control import CloudflareCacheControlMiddleware
    
    app = AsyncMock()
    middleware = CloudflareCacheControlMiddleware(app)
    
    scope = {"type": "websocket"}
    receive = AsyncMock()
    send = AsyncMock()
    
    await middleware(scope, receive, send)
    app.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cloudflare_cache_control_adds_headers():
    """Test CloudflareCacheControlMiddleware adds cache control headers."""
    from backend.api.middleware.cache_control import CloudflareCacheControlMiddleware
    
    # Mock app that actually sends a response
    async def mock_app(scope, receive, send):
        await send({
            "type": "http.response.start",
            "status": 200,
            "headers": [(b"content-type", b"application/json")]
        })
        await send({"type": "http.response.body", "body": b'{"test": "data"}'})
    
    middleware = CloudflareCacheControlMiddleware(mock_app)
    
    scope = {"type": "http", "path": "/api/test"}
    receive = AsyncMock()
    
    # Capture send calls
    send_calls = []
    async def mock_send(message):
        send_calls.append(message)
    
    await middleware(scope, receive, mock_send)
    
    # Should have modified the response headers
    assert len(send_calls) > 0
    
    # Check that cache control headers were added
    response_start = next(msg for msg in send_calls if msg["type"] == "http.response.start")
    headers_dict = {k: v for k, v in response_start.get("headers", [])}
    assert b"cache-control" in headers_dict


# ============================================================================
# Tests for RateLimitMiddleware
# ============================================================================

@pytest.mark.unit
def test_rate_limit_middleware_init_with_limits():
    """Test RateLimitMiddleware initialization with custom limits."""
    from backend.api.middleware.cache_control import RateLimitMiddleware
    
    app = MagicMock()
    middleware = RateLimitMiddleware(
        app, 
        max_requests=100,
        window_seconds=60
    )
    
    assert middleware.app == app
    assert middleware.max_requests == 100
    assert middleware.window_seconds == 60


@pytest.mark.unit
@pytest.mark.asyncio
async def test_rate_limit_middleware_allows_healthy_request():
    """Test RateLimitMiddleware allows healthy requests."""
    from backend.api.middleware.cache_control import RateLimitMiddleware
    
    app = AsyncMock()
    middleware = RateLimitMiddleware(app, max_requests=100, window_seconds=60)
    
    scope = {
        "type": "http",
        "path": "/api/test",
        "client": ("192.168.1.1", 12345)
    }
    receive = AsyncMock()
    send = AsyncMock()
    
    await middleware(scope, receive, send)
    app.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_rate_limit_middleware_health_path_bypass():
    """Test RateLimitMiddleware bypasses health check paths."""
    from backend.api.middleware.cache_control import RateLimitMiddleware
    
    app = AsyncMock()
    middleware = RateLimitMiddleware(app, max_requests=60, window_seconds=60)
    
    scope = {"type": "http", "path": "/health"}
    receive = AsyncMock()
    send = AsyncMock()
    
    await middleware(scope, receive, send)
    app.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_rate_limit_middleware_webhook_path_bypass():
    """Test RateLimitMiddleware bypasses webhook paths."""
    from backend.api.middleware.cache_control import RateLimitMiddleware
    
    app = AsyncMock()
    middleware = RateLimitMiddleware(app, max_requests=60, window_seconds=60)
    
    scope = {"type": "http", "path": "/webhooks/receive"}
    receive = AsyncMock()
    send = AsyncMock()
    
    await middleware(scope, receive, send)
    app.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_rate_limit_middleware_non_http():
    """Test RateLimitMiddleware passes through non-HTTP scopes."""
    from backend.api.middleware.cache_control import RateLimitMiddleware
    
    app = AsyncMock()
    middleware = RateLimitMiddleware(app, max_requests=60, window_seconds=60)
    
    scope = {"type": "websocket"}
    receive = AsyncMock()
    send = AsyncMock()
    
    await middleware(scope, receive, send)
    app.assert_called_once()


# ============================================================================
# Tests for helper functions
# ============================================================================

@pytest.mark.unit
def test_client_identifier_asgi():
    """Test client identifier extraction."""
    from backend.api.middleware.cache_control import _client_identifier_asgi
    
    # Test with X-Forwarded-For header
    scope = {
        "headers": [(b"x-forwarded-for", b"192.168.1.1")]
    }
    result = _client_identifier_asgi(scope)
    assert result == "192.168.1.1"


@pytest.mark.unit
def test_client_identifier_asgi_fallback():
    """Test client identifier fallback to scope client."""
    from backend.api.middleware.cache_control import _client_identifier_asgi
    
    scope = {
        "headers": [],
        "client": ("10.0.0.1", 12345)
    }
    result = _client_identifier_asgi(scope)
    assert result == "10.0.0.1"


@pytest.mark.unit
def test_client_identifier_asgi_unknown():
    """Test client identifier returns unknown when no info."""
    from backend.api.middleware.cache_control import _client_identifier_asgi
    
    scope = {"headers": []}
    result = _client_identifier_asgi(scope)
    assert result == "unknown"

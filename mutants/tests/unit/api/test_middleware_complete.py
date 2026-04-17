"""Tests for backend.api.middleware module.

Tests for ASGI middleware including APIKeyMiddleware, BodySizeLimitMiddleware,
RateLimitMiddleware, and security middleware.
"""
import pytest
from unittest.mock import MagicMock, AsyncMock, patch
import time
import os


# ============================================================================
# Tests for SENSITIVE_FIELDS and SENSITIVE_HEADERS constants
# ============================================================================

@pytest.mark.unit
def test_sensitive_fields_defined():
    """Test that SENSITIVE_FIELDS constant is defined."""
    from backend.api.middleware.cache_control import SENSITIVE_FIELDS
    
    assert "password" in SENSITIVE_FIELDS
    assert "token" in SENSITIVE_FIELDS
    assert "api_key" in SENSITIVE_FIELDS
    assert "secret" in SENSITIVE_FIELDS


@pytest.mark.unit
def test_sensitive_headers_defined():
    """Test that SENSITIVE_HEADERS constant is defined."""
    from backend.api.middleware.cache_control import SENSITIVE_HEADERS
    
    assert "authorization" in SENSITIVE_HEADERS
    assert "x-api-key" in SENSITIVE_HEADERS
    assert "cookie" in SENSITIVE_HEADERS


# ============================================================================
# Tests for _client_identifier_asgi function
# ============================================================================

@pytest.mark.unit
def test_client_identifier_asgi_with_forwarded_for():
    """Test _client_identifier_asgi extracts x-forwarded-for."""
    from backend.api.middleware.cache_control import _client_identifier_asgi
    
    scope = {
        "headers": [(b"x-forwarded-for", b"192.168.1.1, 10.0.0.1")]
    }
    
    result = _client_identifier_asgi(scope)
    assert result == "192.168.1.1"


@pytest.mark.unit
def test_client_identifier_asgi_with_client():
    """Test _client_identifier_asgi falls back to client."""
    from backend.api.middleware.cache_control import _client_identifier_asgi
    
    scope = {
        "headers": [],
        "client": ("10.0.0.1", 12345)
    }
    
    result = _client_identifier_asgi(scope)
    assert result == "10.0.0.1"


@pytest.mark.unit
def test_client_identifier_asgi_unknown():
    """Test _client_identifier_asgi returns unknown when no info."""
    from backend.api.middleware.cache_control import _client_identifier_asgi
    
    scope = {"headers": []}
    
    result = _client_identifier_asgi(scope)
    assert result == "unknown"


# ============================================================================
# Tests for APIKeyMiddleware
# ============================================================================

@pytest.mark.unit
@pytest.mark.asyncio
async def test_api_key_middleware_init():
    """Test APIKeyMiddleware initialization."""
    from backend.api.middleware.cache_control import APIKeyMiddleware
    
    app = MagicMock()
    middleware = APIKeyMiddleware(app, api_key="test_key", protected_prefixes={"/api/"})
    
    assert middleware.app == app
    assert middleware.api_key == "test_key"
    assert "/api/" in middleware.protected_prefixes


@pytest.mark.unit
@pytest.mark.asyncio
async def test_api_key_middleware_test_mode_bypass():
    """Test APIKeyMiddleware bypasses in TEST_MODE."""
    from backend.api.middleware.cache_control import APIKeyMiddleware
    
    app = AsyncMock()
    middleware = APIKeyMiddleware(app, api_key="test_key")
    
    scope = {"type": "http", "path": "/api/test"}
    receive = AsyncMock()
    send = AsyncMock()
    
    with patch.dict(os.environ, {"TEST_MODE": "true"}):
        await middleware(scope, receive, send)
        
    app.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_api_key_middleware_no_api_key():
    """Test APIKeyMiddleware allows all when no API key configured."""
    from backend.api.middleware.cache_control import APIKeyMiddleware
    
    app = AsyncMock()
    middleware = APIKeyMiddleware(app, api_key="")
    
    scope = {"type": "http", "path": "/api/test"}
    receive = AsyncMock()
    send = AsyncMock()
    
    await middleware(scope, receive, send)
    app.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_api_key_middleware_unprotected_path():
    """Test APIKeyMiddleware allows unprotected paths."""
    from backend.api.middleware.cache_control import APIKeyMiddleware
    
    app = AsyncMock()
    middleware = APIKeyMiddleware(app, api_key="secret_key", protected_prefixes={"/api/"})
    
    scope = {"type": "http", "path": "/health"}
    receive = AsyncMock()
    send = AsyncMock()
    
    await middleware(scope, receive, send)
    app.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_api_key_middleware_valid_key():
    """Test APIKeyMiddleware allows request with valid API key."""
    from backend.api.middleware.cache_control import APIKeyMiddleware
    
    app = AsyncMock()
    middleware = APIKeyMiddleware(app, api_key="valid_key", protected_prefixes={"/api/"})
    
    scope = {
        "type": "http", 
        "path": "/api/test",
        "headers": [(b"x-api-key", b"valid_key")]
    }
    receive = AsyncMock()
    send = AsyncMock()
    
    await middleware(scope, receive, send)
    app.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_api_key_middleware_invalid_key():
    """Test APIKeyMiddleware rejects request with invalid API key."""
    import os
    from backend.api.middleware.cache_control import APIKeyMiddleware
    
    # Ensure TEST_MODE is not set so auth is enforced
    old_test_mode = os.environ.pop("TEST_MODE", None)
    
    try:
        app = AsyncMock()
        middleware = APIKeyMiddleware(app, api_key="valid_key", protected_prefixes={"/api/"})
        
        scope = {
            "type": "http", 
            "path": "/api/test",
            "headers": [(b"x-api-key", b"invalid_key")]
        }
        receive = AsyncMock()
        send = AsyncMock()
        
        await middleware(scope, receive, send)
        
        # Should send 401 response, not call app
        assert send.call_count == 2  # start + body
        assert not app.called
    finally:
        # Restore TEST_MODE if it was set
        if old_test_mode is not None:
            os.environ["TEST_MODE"] = old_test_mode


@pytest.mark.unit
@pytest.mark.asyncio
async def test_api_key_middleware_bearer_token():
    """Test APIKeyMiddleware accepts Bearer token in Authorization header."""
    from backend.api.middleware.cache_control import APIKeyMiddleware
    
    app = AsyncMock()
    middleware = APIKeyMiddleware(app, api_key="valid_key", protected_prefixes={"/api/"})
    
    scope = {
        "type": "http", 
        "path": "/api/test",
        "headers": [(b"authorization", b"Bearer valid_key")]
    }
    receive = AsyncMock()
    send = AsyncMock()
    
    await middleware(scope, receive, send)
    app.assert_called_once()


# ============================================================================
# Tests for BodySizeLimitMiddleware
# ============================================================================

@pytest.mark.unit
@pytest.mark.asyncio
async def test_body_size_limit_middleware_init():
    """Test BodySizeLimitMiddleware initialization."""
    from backend.api.middleware.cache_control import BodySizeLimitMiddleware
    
    app = MagicMock()
    middleware = BodySizeLimitMiddleware(app, max_body_bytes=1024*1024)
    
    assert middleware.app == app
    assert middleware.max_body_bytes == 1024*1024


@pytest.mark.unit
@pytest.mark.asyncio
async def test_body_size_limit_middleware_options_request():
    """Test BodySizeLimitMiddleware allows OPTIONS requests."""
    from backend.api.middleware.cache_control import BodySizeLimitMiddleware
    
    app = AsyncMock()
    middleware = BodySizeLimitMiddleware(app)
    
    scope = {"type": "http", "method": "OPTIONS"}
    receive = AsyncMock()
    send = AsyncMock()
    
    await middleware(scope, receive, send)
    app.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_body_size_limit_middleware_non_http():
    """Test BodySizeLimitMiddleware passes through non-HTTP scopes."""
    from backend.api.middleware.cache_control import BodySizeLimitMiddleware
    
    app = AsyncMock()
    middleware = BodySizeLimitMiddleware(app)
    
    scope = {"type": "websocket"}
    receive = AsyncMock()
    send = AsyncMock()
    
    await middleware(scope, receive, send)
    app.assert_called_once()


# ============================================================================
# Tests for RateLimitMiddleware
# ============================================================================

@pytest.mark.unit
def test_rate_limit_middleware_init():
    """Test RateLimitMiddleware initialization."""
    from backend.api.middleware.cache_control import RateLimitMiddleware
    
    app = MagicMock()
    middleware = RateLimitMiddleware(app, max_requests=60, window_seconds=60)
    
    assert middleware.app == app
    assert middleware.max_requests == 60
    assert middleware.window_seconds == 60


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
# Tests for logger
# ============================================================================

@pytest.mark.unit
def test_middleware_logger_exists():
    """Test that middleware module or submodules have logger."""
    from backend.api import middleware
    from backend.api.middleware import cache_control
    
    # Check if cache_control submodule has logger (common pattern)
    assert hasattr(cache_control, 'logger'), "cache_control should have logger"
    assert cache_control.logger is not None

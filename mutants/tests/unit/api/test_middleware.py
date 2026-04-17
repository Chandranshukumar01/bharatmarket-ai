"""Tests for middleware (backend/api/middleware package).

API middleware tests for API key validation and sensitive data handling.
"""
import pytest
from unittest.mock import MagicMock, AsyncMock, patch
import backend.api.middleware as middleware_module
from backend.api.middleware.cache_control import (
    SENSITIVE_FIELDS,
    SENSITIVE_HEADERS,
)


@pytest.mark.unit
def test_sensitive_fields_defined():
    """Test SENSITIVE_FIELDS constant is defined."""
    assert "password" in SENSITIVE_FIELDS
    assert "token" in SENSITIVE_FIELDS
    assert "api_key" in SENSITIVE_FIELDS
    assert "secret" in SENSITIVE_FIELDS


@pytest.mark.unit
def test_sensitive_headers_defined():
    """Test SENSITIVE_HEADERS constant is defined."""
    assert "authorization" in SENSITIVE_HEADERS
    assert "x-api-key" in SENSITIVE_HEADERS
    assert "cookie" in SENSITIVE_HEADERS


@pytest.mark.unit
def test_client_identifier_asgi_with_forwarded():
    """Test _client_identifier_asgi extracts IP from X-Forwarded-For."""
    scope = {
        "headers": [
            (b"x-forwarded-for", b"203.0.113.195, 70.41.3.18")
        ]
    }
    
    result = middleware_module._client_identifier_asgi(scope)
    
    assert result == "203.0.113.195"


@pytest.mark.unit
def test_client_identifier_asgi_with_client():
    """Test _client_identifier_asgi falls back to client."""
    scope = {
        "headers": [],
        "client": ("192.168.1.1", 12345)
    }
    
    result = middleware_module._client_identifier_asgi(scope)
    
    assert result == "192.168.1.1"


@pytest.mark.unit
def test_client_identifier_asgi_unknown():
    """Test _client_identifier_asgi returns unknown when no info."""
    scope = {
        "headers": [],
        "client": None
    }
    
    result = middleware_module._client_identifier_asgi(scope)
    
    assert result == "unknown"


@pytest.mark.unit
def test_api_key_middleware_init():
    """Test APIKeyMiddleware initialization."""
    app = MagicMock()
    middleware = middleware_module.APIKeyMiddleware(
        app=app,
        api_key="test-api-key",
        protected_prefixes={"/api/"}
    )
    
    assert middleware.app == app
    assert middleware.api_key == "test-api-key"
    assert "/api/" in middleware.protected_prefixes


@pytest.mark.unit
def test_api_key_middleware_init_defaults():
    """Test APIKeyMiddleware with default values."""
    app = MagicMock()
    middleware = middleware_module.APIKeyMiddleware(app=app, api_key="key")
    
    assert middleware.api_key == "key"
    assert "/api/" in middleware.protected_prefixes


@pytest.mark.unit
@pytest.mark.asyncio
async def test_api_key_middleware_test_mode_bypass():
    """Test APIKeyMiddleware bypasses in TEST_MODE."""
    app = AsyncMock()
    middleware = middleware_module.APIKeyMiddleware(app=app, api_key="key")
    
    scope = {"type": "http", "path": "/api/protected"}
    receive = AsyncMock()
    send = AsyncMock()
    
    with patch.dict('os.environ', {'TEST_MODE': 'true'}):
        await middleware(scope, receive, send)
        
        app.assert_awaited_once_with(scope, receive, send)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_api_key_middleware_no_api_key():
    """Test APIKeyMiddleware allows all when no API key set."""
    app = AsyncMock()
    middleware = middleware_module.APIKeyMiddleware(app=app, api_key="")
    
    scope = {"type": "http", "path": "/api/protected"}
    receive = AsyncMock()
    send = AsyncMock()
    
    await middleware(scope, receive, send)
    
    app.assert_awaited_once_with(scope, receive, send)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_api_key_middleware_non_http():
    """Test APIKeyMiddleware allows non-HTTP requests."""
    app = AsyncMock()
    middleware = middleware_module.APIKeyMiddleware(app=app, api_key="key")
    
    scope = {"type": "websocket", "path": "/ws"}
    receive = AsyncMock()
    send = AsyncMock()
    
    await middleware(scope, receive, send)
    
    app.assert_awaited_once_with(scope, receive, send)

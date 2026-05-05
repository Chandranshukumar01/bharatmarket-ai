"""Tests for middleware (backend/api/middleware package).

API middleware tests for API key validation and sensitive data handling.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import apps.backend.api.middleware as middleware_module


@pytest.mark.unit
@pytest.mark.timeout(5)
@pytest.mark.parametrize(
    "scope,expected",
    [
        (
            {"headers": [(b"x-forwarded-for", b"203.0.113.195, 70.41.3.18")]},
            "203.0.113.195",
        ),  # X-Forwarded-For
        ({"headers": [], "client": ("192.168.1.1", 12345)}, "192.168.1.1"),  # Client fallback
        ({"headers": [], "client": None}, "unknown"),  # No info
    ],
)
def test_client_identifier_asgi(scope, expected):
    """Test _client_identifier_asgi extracts identifier from various sources."""
    result = middleware_module._client_identifier_asgi(scope)
    assert result == expected


@pytest.mark.unit
def test_api_key_middleware_init():
    """Test APIKeyMiddleware initialization."""
    app = MagicMock()
    middleware = middleware_module.APIKeyMiddleware(
        app=app, api_key="test-api-key", protected_prefixes={"/api/"}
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

    with patch.dict("os.environ", {"TEST_MODE": "true"}):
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

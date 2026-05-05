"""Tests for MetricsAuthMiddleware (backend/api/middleware/metrics_auth.py).

Bearer token authentication tests for /metrics endpoint.
"""

from unittest.mock import AsyncMock

import pytest

from apps.backend.api.middleware.metrics_auth import MetricsAuthMiddleware


@pytest.mark.unit
def test_middleware_init():
    """Test middleware initialization stores secret token."""
    app = AsyncMock()
    middleware = MetricsAuthMiddleware(app, secret_token="test-token-123")

    assert middleware.secret_token == "test-token-123"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_metrics_endpoint_invalid_auth_format():
    """Requests with invalid auth format must get 401."""
    app = AsyncMock()
    middleware = MetricsAuthMiddleware(app, secret_token="token-123")

    scope = {
        "type": "http",
        "path": "/metrics",
        "headers": [(b"authorization", b"Basic dXNlcjpwYXNz")],
    }

    async def assert_401(message):
        if message["type"] == "http.response.start":
            assert message["status"] == 401

    await middleware(scope, AsyncMock(), assert_401)
    app.assert_not_called()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_non_metrics_path_passes_through():
    """Requests to non-/metrics paths must pass through to app."""
    app = AsyncMock()
    middleware = MetricsAuthMiddleware(app, secret_token="token-123")

    scope = {"type": "http", "path": "/api/v1/campaigns", "headers": []}

    await middleware(scope, AsyncMock(), AsyncMock())
    app.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_valid_token_allows_metrics():
    """Correct Bearer token must allow /metrics access."""
    app = AsyncMock()
    token = "my-secret-token"
    middleware = MetricsAuthMiddleware(app, secret_token=token)

    scope = {
        "type": "http",
        "path": "/metrics",
        "headers": [(b"authorization", f"Bearer {token}".encode())],
    }

    await middleware(scope, AsyncMock(), AsyncMock())
    app.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_wrong_token_returns_401():
    """Wrong token must return 401."""
    app = AsyncMock()
    middleware = MetricsAuthMiddleware(app, secret_token="correct-token")

    scope = {
        "type": "http",
        "path": "/metrics",
        "headers": [(b"authorization", b"Bearer wrong-token")],
    }

    async def assert_401(message):
        if message["type"] == "http.response.start":
            assert message["status"] == 401

    await middleware(scope, AsyncMock(), assert_401)
    app.assert_not_called()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_metrics_with_trailing_slash():
    """Requests to /metrics/ (with trailing slash) must also be protected."""
    app = AsyncMock()
    middleware = MetricsAuthMiddleware(app, secret_token="token-123")

    scope = {"type": "http", "path": "/metrics/", "headers": []}

    async def assert_401(message):
        if message["type"] == "http.response.start":
            assert message["status"] == 401

    await middleware(scope, AsyncMock(), assert_401)
    app.assert_not_called()


@pytest.mark.unit
@pytest.mark.parametrize(
    "str1,str2,expected",
    [
        ("secret123", "secret123", True),  # Equal strings
        ("secret123", "different", False),  # Different content
        ("short", "much-longer-string", False),  # Different lengths
    ],
)
def test_constant_time_compare(str1, str2, expected):
    """Constant-time comparison returns expected result for all cases."""
    middleware = MetricsAuthMiddleware(AsyncMock(), secret_token="test")

    result = middleware._constant_time_compare(str1, str2)

    assert result is expected

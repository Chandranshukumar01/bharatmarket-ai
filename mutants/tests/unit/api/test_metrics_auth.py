"""Tests for MetricsAuthMiddleware (backend/api/middleware/metrics_auth.py).

Bearer token authentication tests for /metrics endpoint.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi import Request
from fastapi.responses import JSONResponse

from backend.api.middleware.metrics_auth import MetricsAuthMiddleware


@pytest.mark.unit
def test_middleware_init():
    """Test middleware initialization stores secret token."""
    app = AsyncMock()
    middleware = MetricsAuthMiddleware(app, secret_token="test-token-123")
    
    assert middleware.secret_token == "test-token-123"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_metrics_endpoint_requires_auth_header():
    """Requests to /metrics without auth header must get 401."""
    app = AsyncMock()
    middleware = MetricsAuthMiddleware(app, secret_token="correct-token-123")
    
    # Create mock request
    request = MagicMock(spec=Request)
    request.url.path = "/metrics"
    request.headers.get.return_value = ""  # No auth header
    request.client.host = "127.0.0.1"
    
    call_next = AsyncMock()
    response = await middleware.dispatch(request, call_next)
    
    assert isinstance(response, JSONResponse)
    assert response.status_code == 401
    call_next.assert_not_awaited()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_metrics_endpoint_invalid_auth_format():
    """Requests with invalid auth format must get 401."""
    app = AsyncMock()
    middleware = MetricsAuthMiddleware(app, secret_token="token-123")
    
    request = MagicMock(spec=Request)
    request.url.path = "/metrics"
    request.headers.get.return_value = "Basic dXNlcjpwYXNz"  # Wrong format
    request.client.host = "127.0.0.1"
    
    call_next = AsyncMock()
    response = await middleware.dispatch(request, call_next)
    
    assert isinstance(response, JSONResponse)
    assert response.status_code == 401


@pytest.mark.unit
@pytest.mark.asyncio
async def test_non_metrics_path_passes_through():
    """Requests to non-/metrics paths must pass through to app."""
    app = AsyncMock()
    middleware = MetricsAuthMiddleware(app, secret_token="token-123")
    
    request = MagicMock(spec=Request)
    request.url.path = "/api/v1/campaigns"
    
    call_next = AsyncMock()
    await middleware.dispatch(request, call_next)
    
    call_next.assert_awaited_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_valid_token_allows_metrics():
    """Correct Bearer token must allow /metrics access."""
    app = AsyncMock()
    token = "my-secret-token"
    middleware = MetricsAuthMiddleware(app, secret_token=token)
    
    request = MagicMock(spec=Request)
    request.url.path = "/metrics"
    request.headers.get.return_value = f"Bearer {token}"
    request.client.host = "127.0.0.1"
    
    call_next = AsyncMock()
    await middleware.dispatch(request, call_next)
    
    call_next.assert_awaited_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_wrong_token_returns_401():
    """Wrong token must return 401."""
    app = AsyncMock()
    middleware = MetricsAuthMiddleware(app, secret_token="correct-token")
    
    request = MagicMock(spec=Request)
    request.url.path = "/metrics"
    request.headers.get.return_value = "Bearer wrong-token"
    request.client.host = "127.0.0.1"
    
    call_next = AsyncMock()
    response = await middleware.dispatch(request, call_next)
    
    assert isinstance(response, JSONResponse)
    assert response.status_code == 401
    call_next.assert_not_awaited()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_metrics_with_trailing_slash():
    """Requests to /metrics/ (with trailing slash) must also be protected."""
    app = AsyncMock()
    middleware = MetricsAuthMiddleware(app, secret_token="token-123")
    
    request = MagicMock(spec=Request)
    request.url.path = "/metrics/"
    request.headers.get.return_value = ""  # No auth
    request.client.host = "127.0.0.1"
    
    call_next = AsyncMock()
    response = await middleware.dispatch(request, call_next)
    
    assert isinstance(response, JSONResponse)
    assert response.status_code == 401


@pytest.mark.unit
def test_constant_time_compare_equal():
    """Constant-time comparison returns True for equal strings."""
    middleware = MetricsAuthMiddleware(AsyncMock(), secret_token="test")
    
    result = middleware._constant_time_compare("secret123", "secret123")
    
    assert result is True


@pytest.mark.unit
def test_constant_time_compare_different():
    """Constant-time comparison returns False for different strings."""
    middleware = MetricsAuthMiddleware(AsyncMock(), secret_token="test")
    
    result = middleware._constant_time_compare("secret123", "different")
    
    assert result is False


@pytest.mark.unit
def test_constant_time_compare_different_lengths():
    """Constant-time comparison returns False for different length strings."""
    middleware = MetricsAuthMiddleware(AsyncMock(), secret_token="test")
    
    result = middleware._constant_time_compare("short", "much-longer-string")
    
    assert result is False

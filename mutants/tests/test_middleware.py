"""Tests for API middleware - security, rate limiting, and body size."""

import pytest
from unittest.mock import AsyncMock, Mock, patch
from starlette.requests import Request
from starlette.responses import JSONResponse


class TestAPIKeyMiddleware:
    """Test API key authentication middleware."""

    @pytest.mark.asyncio
    async def test_allows_request_with_valid_api_key(self):
        """Should pass through with correct API key."""
        from backend.api.middleware import APIKeyMiddleware

        app_mock = Mock()
        middleware = APIKeyMiddleware(app_mock, api_key="test-secret-key")

        request = Mock(spec=Request)
        request.url = Mock()
        request.url.path = "/api/v1/campaigns"
        request.headers = {"x-api-key": "test-secret-key"}
        request.method = "GET"

        call_next = AsyncMock(return_value=Mock(status_code=200))
        response = await middleware.dispatch(request, call_next)

        call_next.assert_called_once()

    @pytest.mark.asyncio
    async def test_blocks_request_with_invalid_api_key(self):
        """Should return 401 with wrong API key."""
        from backend.api.middleware import APIKeyMiddleware

        app_mock = Mock()
        middleware = APIKeyMiddleware(app_mock, api_key="test-secret-key")

        request = Mock(spec=Request)
        request.url = Mock()
        request.url.path = "/api/v1/campaigns"
        request.headers = {"x-api-key": "wrong-key"}
        request.method = "GET"

        call_next = AsyncMock()
        response = await middleware.dispatch(request, call_next)

        assert response.status_code == 401
        call_next.assert_not_called()

    @pytest.mark.asyncio
    async def test_allows_non_api_paths_without_key(self):
        """Non-API paths should not require authentication."""
        from backend.api.middleware import APIKeyMiddleware

        app_mock = Mock()
        middleware = APIKeyMiddleware(app_mock, api_key="test-secret-key")

        request = Mock(spec=Request)
        request.url = Mock()
        request.url.path = "/health"
        request.headers = {}
        request.method = "GET"

        call_next = AsyncMock(return_value=Mock(status_code=200))
        response = await middleware.dispatch(request, call_next)

        call_next.assert_called_once()

    @pytest.mark.asyncio
    async def test_allows_all_when_no_api_key_configured(self):
        """With empty API key, all requests pass through."""
        from backend.api.middleware import APIKeyMiddleware

        app_mock = Mock()
        middleware = APIKeyMiddleware(app_mock, api_key="")

        request = Mock(spec=Request)
        request.url = Mock()
        request.url.path = "/api/v1/campaigns"
        request.headers = {}
        request.method = "GET"

        call_next = AsyncMock(return_value=Mock(status_code=200))
        response = await middleware.dispatch(request, call_next)

        call_next.assert_called_once()

    @pytest.mark.asyncio
    async def test_supports_bearer_token_format(self):
        """Should accept Bearer token format."""
        from backend.api.middleware import APIKeyMiddleware

        app_mock = Mock()
        middleware = APIKeyMiddleware(app_mock, api_key="test-secret-key")

        request = Mock(spec=Request)
        request.url = Mock()
        request.url.path = "/api/v1/campaigns"
        request.headers = {"authorization": "Bearer test-secret-key"}
        request.method = "GET"

        call_next = AsyncMock(return_value=Mock(status_code=200))
        response = await middleware.dispatch(request, call_next)

        call_next.assert_called_once()


class TestBodySizeLimitMiddleware:
    """Test request body size limiting."""

    @pytest.mark.asyncio
    async def test_allows_small_body(self):
        """Small request bodies should pass."""
        from backend.api.middleware import BodySizeLimitMiddleware

        app_mock = Mock()
        middleware = BodySizeLimitMiddleware(app_mock, max_body_bytes=1024)

        request = Mock(spec=Request)
        request.method = "POST"
        request.headers = {"content-length": "100"}
        request.body = AsyncMock(return_value=b"x" * 100)

        call_next = AsyncMock(return_value=Mock(status_code=200))
        response = await middleware.dispatch(request, call_next)

        call_next.assert_called_once()

    @pytest.mark.asyncio
    async def test_blocks_large_body_by_content_length(self):
        """Large Content-Length header should be rejected with 413."""
        from backend.api.middleware import BodySizeLimitMiddleware

        app_mock = Mock()
        middleware = BodySizeLimitMiddleware(app_mock, max_body_bytes=1024)

        request = Mock(spec=Request)
        request.method = "POST"
        request.headers = {"content-length": "999999"}

        call_next = AsyncMock()
        response = await middleware.dispatch(request, call_next)

        assert response.status_code == 413

    @pytest.mark.asyncio
    async def test_options_requests_bypass(self):
        """OPTIONS (CORS preflight) should always pass."""
        from backend.api.middleware import BodySizeLimitMiddleware

        app_mock = Mock()
        middleware = BodySizeLimitMiddleware(app_mock, max_body_bytes=1)

        request = Mock(spec=Request)
        request.method = "OPTIONS"

        call_next = AsyncMock(return_value=Mock(status_code=200))
        response = await middleware.dispatch(request, call_next)

        call_next.assert_called_once()


class TestRateLimitMiddleware:
    """Test rate limiting middleware."""

    @pytest.mark.asyncio
    async def test_allows_requests_under_limit(self):
        """Requests under the limit should pass."""
        from backend.api.middleware import RateLimitMiddleware

        app_mock = Mock()
        middleware = RateLimitMiddleware(app_mock, max_requests=10, window_seconds=60)

        request = Mock(spec=Request)
        request.method = "GET"
        request.url = Mock()
        request.url.path = "/api/v1/test"
        request.headers = {}
        request.client = Mock()
        request.client.host = "127.0.0.1"

        call_next = AsyncMock(return_value=Mock(status_code=200))

        with patch("backend.api.middleware.get_redis_client", return_value=None):
            response = await middleware.dispatch(request, call_next)

        call_next.assert_called_once()

    @pytest.mark.asyncio
    async def test_options_bypass_rate_limit(self):
        """OPTIONS requests should bypass rate limiting."""
        from backend.api.middleware import RateLimitMiddleware

        app_mock = Mock()
        middleware = RateLimitMiddleware(app_mock, max_requests=1, window_seconds=60)

        request = Mock(spec=Request)
        request.method = "OPTIONS"

        call_next = AsyncMock(return_value=Mock(status_code=200))
        response = await middleware.dispatch(request, call_next)

        call_next.assert_called_once()

    @pytest.mark.asyncio
    async def test_non_api_paths_bypass_rate_limit(self):
        """Non-API paths should bypass rate limiting."""
        from backend.api.middleware import RateLimitMiddleware

        app_mock = Mock()
        middleware = RateLimitMiddleware(app_mock, max_requests=1, window_seconds=60)

        request = Mock(spec=Request)
        request.method = "GET"
        request.url = Mock()
        request.url.path = "/health"

        call_next = AsyncMock(return_value=Mock(status_code=200))

        with patch("backend.api.middleware.get_redis_client", return_value=None):
            response = await middleware.dispatch(request, call_next)

        call_next.assert_called_once()


class TestClientIdentifier:
    """Test client identification helper."""

    def test_uses_forwarded_for_header(self):
        """Should extract IP from X-Forwarded-For."""
        from backend.api.middleware import _client_identifier

        request = Mock(spec=Request)
        request.headers = {"x-forwarded-for": "1.2.3.4, 5.6.7.8"}
        request.client = Mock()

        result = _client_identifier(request)
        assert result == "1.2.3.4"

    def test_falls_back_to_client_host(self):
        """Should use request.client.host when no forwarded header."""
        from backend.api.middleware import _client_identifier

        request = Mock(spec=Request)
        request.headers = {}
        request.client = Mock()
        request.client.host = "10.0.0.1"

        result = _client_identifier(request)
        assert result == "10.0.0.1"

    def test_returns_unknown_when_no_client(self):
        """Should return 'unknown' when no client info available."""
        from backend.api.middleware import _client_identifier

        request = Mock(spec=Request)
        request.headers = {}
        request.client = None

        result = _client_identifier(request)
        assert result == "unknown"

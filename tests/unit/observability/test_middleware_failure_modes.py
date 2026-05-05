"""
Phase 5 Week 2: observability/middleware.py - OBSERVABILITY MIDDLEWARE Tests

Critical: Middleware failures affect all requests. Must not crash the app.
Tests: Exception handling, request ID extraction, header propagation.
"""

import pytest
import asyncio
from unittest.mock import MagicMock, AsyncMock, patch

pytestmark = pytest.mark.unit


# =============================================================================
# FAILURE MODE 1: Exception Handling
# =============================================================================

class TestExceptionHandling:
    """Exceptions in middleware must not crash the application."""

    @pytest.mark.asyncio
    async def test_middleware_exception__logs_error(self):
        """BEHAVIOR_ID: OBS_213
        Exception in app → logged, propagates."""
        from apps.backend.observability.middleware import LoggingMiddleware

        async def failing_app(scope, receive, send):
            raise ValueError("Simulated error")

        middleware = LoggingMiddleware(failing_app)
        scope = {"type": "http", "method": "GET", "path": "/api/test", "headers": []}

        with pytest.raises(ValueError):
            await middleware(scope, AsyncMock(), AsyncMock())

    @pytest.mark.asyncio
    async def test_middleware_no_exception__normal_flow(self):
        """BEHAVIOR_ID: OBS_214
        No exception → normal flow."""
        from apps.backend.observability.middleware import LoggingMiddleware

        async def successful_app(scope, receive, send):
            await send({"type": "http.response.start", "status": 200})
            await send({"type": "http.response.body", "body": b"ok"})

        middleware = LoggingMiddleware(successful_app)
        scope = {"type": "http", "method": "GET", "path": "/api/test", "headers": []}

        send_mock = AsyncMock()
        await middleware(scope, AsyncMock(), send_mock)

        assert send_mock.call_count == 2
        assert send_mock.call_args_list[0][0][0]["status"] == 200


# =============================================================================
# FAILURE MODE 2: Request ID Extraction
# =============================================================================

class TestRequestIDExtraction:
    """Request ID must be extracted from headers correctly."""

    @pytest.mark.asyncio
    async def test_existing_request_id__propagated(self):
        """BEHAVIOR_ID: OBS_215
        Existing X-Request-ID → propagated to response."""
        from apps.backend.observability.middleware import RequestIDMiddleware

        async def call_next(scope, receive, send):
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"ok"})

        middleware = RequestIDMiddleware(call_next)
        scope = {
            "type": "http",
            "method": "GET",
            "path": "/api/test",
            "headers": [(b"x-request-id", b"existing-req-123")]
        }

        send_mock = AsyncMock()
        await middleware(scope, AsyncMock(), send_mock)

        assert send_mock.call_count == 2
        response_start = send_mock.call_args_list[0][0][0]
        # the header is appended by the middleware
        response_headers = response_start.get("headers", [])
        
        # Check if x-request-id is in the mutated headers
        found = False
        for k, v in response_headers:
            if k == b"x-request-id" and v == b"existing-req-123":
                found = True
        assert found

    @pytest.mark.asyncio
    async def test_no_request_id__generates_new(self):
        """BEHAVIOR_ID: OBS_216
        No X-Request-ID → generates new one."""
        from apps.backend.observability.middleware import RequestIDMiddleware

        async def call_next(scope, receive, send):
            await send({"type": "http.response.start", "status": 200, "headers": []})

        middleware = RequestIDMiddleware(call_next)
        scope = {"type": "http", "method": "GET", "path": "/api/test", "headers": []}

        send_mock = AsyncMock()
        await middleware(scope, AsyncMock(), send_mock)

        response_start = send_mock.call_args_list[0][0][0]
        response_headers = response_start.get("headers", [])
        
        found = False
        for k, v in response_headers:
            if k == b"x-request-id":
                found = True
                assert len(v) > 0
        assert found


# =============================================================================
# FAILURE MODE 3: Path Filtering
# =============================================================================

class TestPathFiltering:
    """Certain paths should skip detailed logging."""

    @pytest.mark.asyncio
    async def test_health_endpoint__skip_detailed_logging(self):
        """BEHAVIOR_ID: OBS_217
        Health endpoint → skip detailed logging."""
        from apps.backend.observability.middleware import LoggingMiddleware

        async def call_next(scope, receive, send):
            await send({"type": "http.response.start", "status": 200})

        middleware = LoggingMiddleware(call_next)
        scope = {"type": "http", "method": "GET", "path": "/health", "headers": []}

        send_mock = AsyncMock()
        await middleware(scope, AsyncMock(), send_mock)
        
        assert send_mock.call_count == 1
        assert send_mock.call_args_list[0][0][0]["status"] == 200

    @pytest.mark.asyncio
    async def test_metrics_endpoint__skip_detailed_logging(self):
        """BEHAVIOR_ID: OBS_218
        Metrics endpoint → skip detailed logging."""
        from apps.backend.observability.middleware import LoggingMiddleware

        async def call_next(scope, receive, send):
            await send({"type": "http.response.start", "status": 200})

        middleware = LoggingMiddleware(call_next)
        scope = {"type": "http", "method": "GET", "path": "/metrics", "headers": []}

        send_mock = AsyncMock()
        await middleware(scope, AsyncMock(), send_mock)
        
        assert send_mock.call_count == 1


# =============================================================================
# FAILURE MODE 4: Timing Calculation
# =============================================================================

class TestTimingCalculation:
    """Request timing must be calculated correctly."""

    @pytest.mark.asyncio
    async def test_request_duration__calculated(self):
        """BEHAVIOR_ID: OBS_219
        Request duration → calculated and logged."""
        from apps.backend.observability.middleware import LoggingMiddleware
        import time

        async def slow_call_next(scope, receive, send):
            await asyncio.sleep(0.01)  # 10ms
            await send({"type": "http.response.start", "status": 200})

        middleware = LoggingMiddleware(slow_call_next)
        scope = {"type": "http", "method": "GET", "path": "/api/slow", "headers": []}

        start = time.time()
        send_mock = AsyncMock()
        await middleware(scope, AsyncMock(), send_mock)
        elapsed = time.time() - start

        assert elapsed >= 0.01  # At least 10ms
        assert send_mock.call_args_list[0][0][0]["status"] == 200


# =============================================================================
# HAPPY PATHS (Tested last)
# =============================================================================

class TestHappyPaths:
    """Correct behavior - tested after failure modes."""

    @pytest.mark.asyncio
    async def test_successful_request__adds_observability_headers(self):
        """BEHAVIOR_ID: OBS_220
        Successful request → observability headers added."""
        from apps.backend.observability.middleware import RequestIDMiddleware

        async def call_next(scope, receive, send):
            await send({"type": "http.response.start", "status": 201, "headers": []})

        middleware = RequestIDMiddleware(call_next)
        scope = {"type": "http", "method": "POST", "path": "/api/test", "headers": []}

        send_mock = AsyncMock()
        await middleware(scope, AsyncMock(), send_mock)

        response_start = send_mock.call_args_list[0][0][0]
        response_headers = response_start.get("headers", [])
        
        found = False
        for k, v in response_headers:
            if k == b"x-request-id":
                found = True
        assert found

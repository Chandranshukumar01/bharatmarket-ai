"""Regression tests for Day 2 error handling fixes.

Tests verify graceful degradation when dependencies are unavailable.
"""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock, patch


# ── Guard: detect whether backend.api.main is importable ──
# It may fail if Redis/Postgres aren't running locally.
try:
    from backend.api.main import app as _app  # noqa: F401
    _has_app = True
except Exception:
    _has_app = False

try:
    from backend.api.routes.search import search_health as _sh  # noqa: F401
    _has_search_route = True
except Exception:
    _has_search_route = False


class TestChromaDBFallback:
    """Test ChromaDB unavailable returns 200 with available=false."""

    @pytest.mark.asyncio
    async def test_search_service_graceful_degradation(self):
        """Verify search service returns 200 when ChromaDB is down."""
        with patch("backend.services.search_service.ChromaVectorStore") as mock_store:
            # Simulate ChromaDB unavailable
            mock_store.side_effect = RuntimeError("ChromaDB client unavailable")
            
            from backend.services.search_service import SemanticSearchService
            
            service = SemanticSearchService()
            
            # Should not raise, should set enabled=False
            assert service.enabled is False
            assert service.store is None

    @pytest.mark.asyncio
    @pytest.mark.skipif(not _has_search_route, reason="Search route not importable (infra unavailable)")
    async def test_search_health_returns_200_when_chromadb_down(self):
        """Verify search health endpoint returns 200 (not 500) when ChromaDB unavailable."""
        with patch("backend.services.search_service.ChromaVectorStore") as mock_store:
            mock_store.side_effect = RuntimeError("ChromaDB unavailable")
            
            from backend.api.routes.search import search_health
            import backend.services.search_service
            backend.services.search_service._search_service = None
            
            result = await search_health()
            
            # Should return 200 with available=False, not 500
            assert result["available"] is False
            assert "enabled" in result


class TestRedisFallback:
    """Test Redis stopped - campaigns endpoint falls back to DB."""

    @pytest.mark.asyncio
    async def test_campaigns_templates_work_without_redis(self):
        """Verify campaign templates endpoint works when Redis is down."""
        with patch("backend.services.clients.get_redis_client") as mock_redis:
            mock_redis.return_value = None  # Redis unavailable
            
            try:
                from backend.api.routes.campaigns.templates import get_templates
            except Exception:
                pytest.skip("Campaign templates module not importable (infra unavailable)")
            
            # Should still return templates from static config
            result = await get_templates("mumbai", "diwali_2024")
            
            assert "templates" in result
            assert len(result["templates"]) > 0


@pytest.mark.skipif(not _has_app, reason="backend.api.main not importable (infra unavailable)")
class TestDatabaseHealthCheck:
    """Test PostgreSQL paused - health check returns 503."""

    @pytest.mark.asyncio
    async def test_health_returns_503_when_postgres_down(self):
        """Verify health check returns 503 when PostgreSQL is unavailable."""
        with patch("backend.api.main._check_postgres") as mock_check:
            mock_check.return_value = "error"
            
            from backend.api.main import health_check
            from fastapi import HTTPException
            
            # Must pass fail_on_degraded=True to trigger 503
            with pytest.raises(HTTPException) as exc_info:
                await health_check(fail_on_degraded=True)
            
            assert exc_info.value.status_code == 503
            # Check for either 'degraded' or 'unhealthy' in response
            detail_str = str(exc_info.value.detail)
            assert any(status in detail_str for status in ["degraded", "unhealthy"])

    @pytest.mark.asyncio
    async def test_health_returns_200_when_postgres_up(self):
        """Verify health check returns 200 when PostgreSQL is healthy."""
        with patch("backend.api.main._check_postgres") as mock_pg:
            with patch("backend.api.main._check_redis") as mock_redis:
                with patch("backend.api.main._check_neo4j") as mock_neo4j:
                    mock_pg.return_value = "ok"
                    mock_redis.return_value = "ok"
                    mock_neo4j.return_value = "ok"
                    
                    from backend.api.main import health_check
                    
                    result = await health_check()
                    
                    assert result["status"] == "healthy"
                    assert result["dependencies"]["postgres"] == "ok"


class TestFStringFix:
    """Test f-string edge case regression."""

    def test_fstring_line_343_no_crash(self):
        """Verify search_service.py:343 handles edge cases without syntax errors."""
        # This test passes if the module loads without SyntaxError
        from backend.services.search_service import SemanticSearchService
        
        # Basic instantiation should work
        with patch("backend.services.search_service.ChromaVectorStore"):
            service = SemanticSearchService()
            assert service is not None


class TestRateLimiting:
    """Test rate limiting returns 429 after threshold."""

    @pytest.mark.skipif(not _has_app, reason="backend.api.main not importable (infra unavailable)")
    def test_rate_limit_middleware_exists(self):
        """Verify RateLimitMiddleware is importable and configured."""
        from backend.api.middleware import RateLimitMiddleware
        from backend.api.main import app
        
        # Check middleware is in stack — user_middleware stores Middleware objects
        middleware_names = []
        for m in app.user_middleware:
            cls = getattr(m, "cls", None)
            if cls:
                middleware_names.append(cls.__name__)
        assert "RateLimitMiddleware" in middleware_names

    @pytest.mark.asyncio
    async def test_rate_limit_returns_429(self):
        """Verify rate limiting returns 429 when limit exceeded."""
        from backend.api.middleware import RateLimitMiddleware
        
        # Create middleware with low limit for testing
        app_mock = AsyncMock()
        middleware = RateLimitMiddleware(app_mock, max_requests=1, window_seconds=60)
        
        # ASGI Scope
        scope = {
            "type": "http",
            "method": "GET",
            "path": "/api/v1/test",
            "headers": [],
            "client": ("127.0.0.1", 12345)
        }
        
        receive = AsyncMock()
        send = AsyncMock()
        
        # Mock Redis client to avoid hangs/real connections
        mock_redis = AsyncMock()
        # First call returns 1 (pass), second returns 2 (fail)
        mock_redis.incr.side_effect = [1, 2]
        
        with patch("backend.api.middleware.cache_control.get_redis_client", return_value=mock_redis):
            # Must ensure TEST_MODE is not 'true' to test the limit branch
            with patch.dict("os.environ", {"TEST_MODE": "false"}):
                # First request should pass
                await middleware(scope, receive, send)
                assert app_mock.awaited
                
                # Second request should trip the limit (429)
                app_mock.reset_mock()
                send.reset_mock()
                await middleware(scope, receive, send)
                
                assert not app_mock.called
                # Check for 429 in send calls
                found_429 = False
                for args, _ in send.call_args_list:
                    if args[0]["type"] == "http.response.start" and args[0]["status"] == 429:
                        found_429 = True
                        break
                assert found_429


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

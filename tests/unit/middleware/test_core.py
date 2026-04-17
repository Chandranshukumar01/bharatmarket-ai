"""Consolidated Middleware Tests for BharatMarket AI.

Standard: 2026 Industrial ASGI (Isolated and Integration)
Merges:
- test_auth_middleware.py
- test_middleware_backfill.py
"""
import pytest
import asyncio
import os
from unittest.mock import MagicMock, AsyncMock, patch
from fastapi import FastAPI, Request, Response
from httpx import AsyncClient, ASGITransport

from backend.api.clerk_auth import ClerkAuthMiddleware
from backend.api.middleware.body_buffer import BodyBufferMiddleware
from backend.api.middleware.cache_control import (
    APIKeyMiddleware,
    BodySizeLimitMiddleware,
    RateLimitMiddleware,
    SecurityHeadersMiddleware as CacheSecurityHeadersMiddleware
)
from backend.api.middleware.metrics_auth import MetricsAuthMiddleware
from backend.api.middleware.security import (
    SecurityHeadersMiddleware as SecurityHeadersBaseMiddleware,
    AdversarialShieldMiddleware,
    SemanticFirewallMiddleware
)
from backend.api.middleware.task_manager import TaskManager, TaskManagerMiddleware

@pytest.mark.unit
@pytest.mark.asyncio
class TestAuthMiddleware:
    """ClerkAuthMiddleware tests focusing on header validation and fallback modes."""

    async def test_auth_missing_header_returns_401(self):
        app = FastAPI()
        app.add_middleware(ClerkAuthMiddleware, public_paths=["/health"])
        @app.get("/api/protected")
        async def protected(): return {"ok": True}

        # Force TEST_MODE=false to ensure auth is active
        with patch.dict(os.environ, {"TEST_MODE": "false", "MOCK_AUTH": "false"}):
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                response = await client.get("/api/protected")
        
        assert response.status_code == 401

@pytest.mark.unit
@pytest.mark.asyncio
class TestTrafficControlMiddleware:
    """Rate limiting and body size constraint tests."""

    async def test_body_size_limit_exceeded(self):
        app = AsyncMock()
        mw = BodySizeLimitMiddleware(app, max_body_bytes=10)
        scope = {"type": "http", "method": "POST", "headers": [(b"content-length", b"100")]}
        send_mock = AsyncMock()
        await mw(scope, AsyncMock(), send_mock)
        
        # Verify 413 Payload Too Large
        args1, _ = send_mock.call_args_list[0]
        assert args1[0]["status"] == 413

    async def test_rate_limit_fallback_memory(self):
        """Should fallback to in-memory rate limiting if Redis fails."""
        app = AsyncMock()
        mw = RateLimitMiddleware(app, max_requests=1, window_seconds=60)
        scope = {"type": "http", "path": "/api/test", "client": ("1.2.3.4", 0)}
        send_mock = AsyncMock()
        
        # Mock redis failure
        mock_redis = AsyncMock()
        mock_redis.incr.side_effect = Exception("Redis Down")
        
        with patch("backend.api.middleware.cache_control.get_redis_client", return_value=mock_redis):
            with patch.dict(os.environ, {"TEST_MODE": "false"}):
                # First request sets 1
                await mw(scope, AsyncMock(), AsyncMock())
                # Second request trips limit
                await mw(scope, AsyncMock(), send_mock)
                
        assert send_mock.call_count == 2
        args1, _ = send_mock.call_args_list[0]
        assert args1[0]["status"] == 429

@pytest.mark.unit
@pytest.mark.asyncio
class TestSecurityFirewallMiddleware:
    """Semantic Firewall and Adversarial Shield tests."""

    async def test_semantic_firewall_blocked(self):
        app = AsyncMock()
        with patch("backend.domain.privacy.semantic_firewall.SemanticFirewall") as mock_fw_class:
            mock_fw = MagicMock()
            mock_fw.inspect_intent.return_value = (False, "Violation")
            mock_fw_class.return_value = mock_fw
            mw = SemanticFirewallMiddleware(app)
            
        scope = {"type": "http", "method": "POST", "path": "/opt", "headers": [], "body": b"content"}
        async def mock_receive():
            return {"type": "http.request", "body": b"content"}
        
        send_mock = AsyncMock()
        await mw(scope, mock_receive, send_mock)
        
        # Verify 403 Forbidden sent via ASGI
        args1, _ = send_mock.call_args_list[0]
        assert args1[0]["status"] == 403

@pytest.mark.unit
@pytest.mark.asyncio
class TestTaskManagerLifecycle:
    """Task Manager tests for clean task destruction."""

    async def test_task_manager_cleanup_on_request_end(self):
        tm = TaskManager()
        async def dummy(): await asyncio.sleep(10)
        tm.spawn(dummy())
        assert len(tm._tasks) == 1
        
        await tm.cancel_all(timeout=0.01)
        assert len(tm._tasks) == 0

@pytest.mark.unit
@pytest.mark.asyncio
class TestUtilityMiddleware:
    """Body buffering and metrics auth tests."""

    async def test_body_buffer_http_replayable(self):
        app = AsyncMock()
        mw = BodyBufferMiddleware(app)
        scope = {"type": "http"}
        messages = [{"type": "http.request", "body": b"part1", "more_body": False}]
        async def mock_receive(): return messages.pop(0)

        await mw(scope, mock_receive, AsyncMock())
        app.assert_called_once()
        assert scope["body"] == b"part1"

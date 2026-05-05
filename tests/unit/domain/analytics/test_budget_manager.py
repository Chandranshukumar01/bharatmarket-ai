"""
Unit Tests: Budget Manager - Free tier resource tracking

Tests for BudgetManager with mocked Redis and local storage fallback.

BEHAVIORS COVERED:
- budget/check_and_increment
- budget/get_status
- budget/limit_enforcement
- budget/key_generation
- budget/singleton_instance
"""

import pytest
import pytest_asyncio
from unittest import mock
from datetime import datetime, timezone

# Mark all tests as async
pytestmark = pytest.mark.asyncio


class TestBudgetManagerUnit:
    """Unit tests with mocked Redis."""

    @pytest_asyncio.fixture
    async def manager_no_redis(self):
        """Create BudgetManager without Redis (local storage mode)."""
        with mock.patch(
            "backend.domain.analytics.budget_manager.get_settings",
            return_value=mock.MagicMock(),
        ):
            with mock.patch(
                "backend.domain.analytics.budget_manager.get_redis_client",
                return_value=None,
            ):
                from backend.domain.analytics.budget_manager import BudgetManager
                bm = BudgetManager()
                yield bm

    @pytest_asyncio.fixture
    async def manager_with_redis(self):
        """Create BudgetManager with mocked Redis."""
        from unittest.mock import AsyncMock
        mock_redis = AsyncMock()
        with mock.patch(
            "backend.domain.analytics.budget_manager.get_settings",
            return_value=mock.MagicMock(),
        ):
            with mock.patch(
                "backend.domain.analytics.budget_manager.get_redis_client",
                return_value=mock_redis,
            ):
                from backend.domain.analytics.budget_manager import BudgetManager
                bm = BudgetManager()
                yield bm, mock_redis

    # ==========================================================================
    # CHECK AND INCREMENT TESTS (LOCAL STORAGE)
    # ==========================================================================

    async def test_check_and_increment_within_limit(self, manager_no_redis):
        """
        BEHAVIOR_ID: BUDGET_001
        BEHAVIOR: Allow usage within limit.
        """
        result = await manager_no_redis.check_and_increment("gemini_api")
        assert result is True

        # Should be able to increment up to limit
        for _ in range(59):  # 60 limit - 1 already used
            result = await manager_no_redis.check_and_increment("gemini_api")
            assert result is True

    async def test_check_and_increment_at_limit(self, manager_no_redis):
        """
        BEHAVIOR_ID: BUDGET_002
        BEHAVIOR: Deny when limit reached.
        """
        # Use up all 60 requests
        for _ in range(60):
            await manager_no_redis.check_and_increment("gemini_api")

        # Next request should be denied
        result = await manager_no_redis.check_and_increment("gemini_api")
        assert result is False

    async def test_check_and_increment_untracked_service(self, manager_no_redis):
        """
        BEHAVIOR_ID: BUDGET_003
        BEHAVIOR: Untracked services always allowed.
        """
        result = await manager_no_redis.check_and_increment("unknown_service")
        assert result is True

    async def test_check_and_increment_different_services(self, manager_no_redis):
        """
        BEHAVIOR_ID: BUDGET_004
        BEHAVIOR: Each service has independent limit.
        """
        # Use gemini_api limit
        for _ in range(60):
            await manager_no_redis.check_and_increment("gemini_api")

        # gemini_api should be denied
        assert await manager_no_redis.check_and_increment("gemini_api") is False

        # resend_emails should still be allowed
        assert await manager_no_redis.check_and_increment("resend_emails") is True

    # ==========================================================================
    # CHECK AND INCREMENT TESTS (REDIS MODE)
    # ==========================================================================

    async def test_check_and_increment_redis_success(self, manager_with_redis):
        """
        BEHAVIOR_ID: BUDGET_005
        BEHAVIOR: Redis atomic increment allows usage.
        """
        manager, mock_redis = manager_with_redis
        mock_redis.incr.return_value = 1  # First usage

        result = await manager.check_and_increment("gemini_api")

        assert result is True
        mock_redis.incr.assert_called_once()
        mock_redis.expire.assert_called_once()

    async def test_check_and_increment_redis_limit_reached(self, manager_with_redis):
        """
        BEHAVIOR_ID: BUDGET_006
        BEHAVIOR: Redis atomic increment denies at limit.
        """
        manager, mock_redis = manager_with_redis
        mock_redis.incr.return_value = 61  # Over limit of 60

        result = await manager.check_and_increment("gemini_api")

        assert result is False
        mock_redis.decr.assert_called_once()  # Should rollback

    async def test_check_and_increment_redis_error_fallback(self, manager_with_redis):
        """
        BEHAVIOR_ID: BUDGET_007
        BEHAVIOR: Redis errors fall back to local storage.
        """
        manager, mock_redis = manager_with_redis
        mock_redis.incr.side_effect = Exception("Redis down")

        # Should not crash, falls back to local
        result = await manager.check_and_increment("gemini_api")
        # In fallback mode, it should work
        assert result is True  # First request allowed back to local

    # ==========================================================================
    # GET STATUS TESTS
    # ==========================================================================

    async def test_get_status_structure(self, manager_no_redis):
        """
        BEHAVIOR_ID: BUDGET_008
        BEHAVIOR: Status includes all tracked services.
        """
        status = await manager_no_redis.get_status()

        assert len(status) == 4  # 4 services defined

        service_names = [s["service"] for s in status]
        assert "gemini_api" in service_names
        assert "resend_emails" in service_names
        assert "render_uptime" in service_names
        assert "supabase_storage" in service_names

    async def test_get_status_fields(self, manager_no_redis):
        """
        BEHAVIOR_ID: BUDGET_009
        BEHAVIOR: Status has all required fields.
        """
        status = await manager_no_redis.get_status()

        for svc in status:
            assert "service" in svc
            assert "used" in svc
            assert "limit" in svc
            assert "percentage" in svc
            assert "status" in svc
            assert "description" in svc
            assert "fallback" in svc
            assert "window" in svc

    async def test_get_status_color_coding(self, manager_no_redis):
        """Status color codes based on usage percentage."""
        # Use 95% of gemini_api (57 out of 60)
        for _ in range(57):
            await manager_no_redis.check_and_increment("gemini_api")

        status = await manager_no_redis.get_status()
        gemini_status = next(s for s in status if s["service"] == "gemini_api")

        assert gemini_status["percentage"] == 95.0
        assert gemini_status["status"] == "red"  # >90% is red

    # ==========================================================================
    # LIMITS CONFIGURATION TESTS
    # ==========================================================================

    async def test_limits_defined(self, manager_no_redis):
        """All service limits properly defined."""
        limits = manager_no_redis.LIMITS

        assert "gemini_api" in limits
        assert limits["gemini_api"]["limit"] == 60
        assert limits["gemini_api"]["window"] == "minute"

        assert "resend_emails" in limits
        assert limits["resend_emails"]["limit"] == 100
        assert limits["resend_emails"]["window"] == "day"

    # ==========================================================================
    # KEY GENERATION TESTS
    # ==========================================================================

    async def test_get_key_minute_window(self, manager_no_redis):
        """Minute window keys include year-month-day-hour-minute."""
        key = manager_no_redis._get_key("gemini_api")
        now = datetime.now(timezone.utc)

        assert key.startswith("budget:gemini_api:")
        assert now.strftime("%Y-%m-%d-%H-%M") in key

    async def test_get_key_day_window(self, manager_no_redis):
        """Day window keys include year-month-day."""
        key = manager_no_redis._get_key("resend_emails")
        now = datetime.now(timezone.utc)

        assert key.startswith("budget:resend_emails:")
        assert now.strftime("%Y-%m-%d") in key

    async def test_get_key_month_window(self, manager_no_redis):
        """Month window keys include year-month."""
        key = manager_no_redis._get_key("render_uptime")
        now = datetime.now(timezone.utc)

        assert key.startswith("budget:render_uptime:")
        assert now.strftime("%Y-%m") in key

    async def test_get_key_total_window(self, manager_no_redis):
        """Total window keys use 'total' suffix."""
        key = manager_no_redis._get_key("supabase_storage")

        assert key == "budget:supabase_storage:total"

    # ==========================================================================
    # SINGLETON TESTS
    # ==========================================================================

    async def test_get_budget_manager_singleton(self):
        """get_budget_manager returns singleton instance."""
        from backend.domain.analytics.budget_manager import (
            get_budget_manager,
            BudgetManager,
        )

        # Reset singleton for test
        import backend.domain.analytics.budget_manager as bm_module
        bm_module._budget_manager = None

        with mock.patch(
            "backend.domain.analytics.budget_manager.get_settings",
            return_value=mock.MagicMock(),
        ):
            with mock.patch(
                "backend.domain.analytics.budget_manager.get_redis_client",
                return_value=None,
            ):
                manager1 = get_budget_manager()
                manager2 = get_budget_manager()

                assert manager1 is manager2
                assert isinstance(manager1, BudgetManager)

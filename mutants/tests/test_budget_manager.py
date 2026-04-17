"""Tests for BudgetManager - free tier resource tracking."""

from unittest.mock import patch


class TestBudgetManager:
    """Test budget manager CRUD and limit enforcement."""

    def test_budget_manager_init(self):
        """BudgetManager should initialize with LIMITS defined."""
        with patch(
            "backend.services.budget_manager.get_redis_client", return_value=None
        ):
            from backend.services.budget_manager import BudgetManager

            manager = BudgetManager()
            assert hasattr(manager, "LIMITS")
            assert "gemini_api" in manager.LIMITS
            assert "resend_emails" in manager.LIMITS

    def test_get_status_returns_list(self):
        """get_status should return a list of service statuses."""
        with patch(
            "backend.services.budget_manager.get_redis_client", return_value=None
        ):
            from backend.services.budget_manager import BudgetManager

            manager = BudgetManager()
            status = manager.get_status()

            assert isinstance(status, list)
            assert len(status) > 0

            # Each item should have required fields
            for item in status:
                assert "service" in item
                assert "used" in item
                assert "limit" in item
                assert "percentage" in item
                assert "status" in item

    def test_check_and_increment_within_limit(self):
        """Should return True when under limit."""
        with patch(
            "backend.services.budget_manager.get_redis_client", return_value=None
        ):
            from backend.services.budget_manager import BudgetManager

            manager = BudgetManager()
            result = manager.check_and_increment("gemini_api")
            assert result is True

    def test_check_and_increment_at_limit(self):
        """Should return False when at limit."""
        with patch(
            "backend.services.budget_manager.get_redis_client", return_value=None
        ):
            from backend.services.budget_manager import BudgetManager

            manager = BudgetManager()
            limit = manager.LIMITS["gemini_api"]["limit"]

            # Fill up to the limit
            for _ in range(limit):
                manager.check_and_increment("gemini_api")

            # Now it should be at the limit
            result = manager.check_and_increment("gemini_api")
            assert result is False

    def test_check_and_increment_unknown_service(self):
        """Unknown services should always pass (not tracked)."""
        with patch(
            "backend.services.budget_manager.get_redis_client", return_value=None
        ):
            from backend.services.budget_manager import BudgetManager

            manager = BudgetManager()
            result = manager.check_and_increment("unknown_service")
            assert result is True

    def test_status_percentage_calculation(self):
        """Percentage should be correct after some usage."""
        with patch(
            "backend.services.budget_manager.get_redis_client", return_value=None
        ):
            from backend.services.budget_manager import BudgetManager

            manager = BudgetManager()
            # Increment a few times
            for _ in range(5):
                manager.check_and_increment("resend_emails")

            status = manager.get_status()
            email_status = [s for s in status if s["service"] == "resend_emails"][0]
            assert email_status["used"] == 5
            assert email_status["percentage"] == 5.0  # 5/100 * 100

    def test_status_color_levels(self):
        """Status level should be color-coded based on percentage."""
        with patch(
            "backend.services.budget_manager.get_redis_client", return_value=None
        ):
            from backend.services.budget_manager import BudgetManager

            manager = BudgetManager()
            status = manager.get_status()

            for item in status:
                assert item["status"] in ("green", "yellow", "red")

    def test_get_budget_manager_singleton(self):
        """get_budget_manager should return a singleton."""
        with patch(
            "backend.services.budget_manager.get_redis_client", return_value=None
        ):
            from backend.services.budget_manager import get_budget_manager

            m1 = get_budget_manager()
            m2 = get_budget_manager()
            assert m1 is m2

    def test_get_key_generates_time_windowed_key(self):
        """_get_key should create time-based keys."""
        with patch(
            "backend.services.budget_manager.get_redis_client", return_value=None
        ):
            from backend.services.budget_manager import BudgetManager

            manager = BudgetManager()
            key = manager._get_key("gemini_api")
            assert key.startswith("budget:gemini_api:")

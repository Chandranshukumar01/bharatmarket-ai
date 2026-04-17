"""
Tests for Email Service
"""

import pytest
from unittest.mock import patch, MagicMock

from backend.services.email_service import EmailService, get_email_service


@pytest.fixture
def email_service():
    return EmailService()


class TestEmailService:
    def test_email_service_initialization(self, email_service):
        assert email_service is not None
        assert hasattr(email_service, "enabled")
        assert hasattr(email_service, "send_campaign_generated")

    def test_get_email_service_singleton(self):
        """Test that get_email_service returns singleton (lines 146-148)."""
        # First call creates instance
        service1 = get_email_service()
        assert service1 is not None

        # Second call returns same instance
        service2 = get_email_service()
        assert service1 is service2

        # Verify global is set
        from backend.services import email_service

        assert email_service._email_service is service1

    @pytest.mark.asyncio
    async def test_send_campaign_disabled(self, email_service):
        """Test that email is skipped when disabled"""
        email_service.enabled = False

        result = await email_service.send_campaign_generated(
            to_email="test@example.com",
            user_name="Test User",
            campaign_data={
                "city": "jaipur",
                "festival": "diwali",
                "business_type": "jewelry",
            },
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_send_campaign_no_api_key(self, email_service):
        """Test that email fails without API key"""
        email_service.enabled = True
        email_service.api_key = ""

        result = await email_service.send_campaign_generated(
            to_email="test@example.com",
            user_name="Test User",
            campaign_data={
                "city": "jaipur",
                "festival": "diwali",
                "business_type": "jewelry",
            },
        )

        assert result is False

    @pytest.mark.asyncio
    @patch("backend.services.email_service.get_budget_manager")
    @patch("backend.services.email_service.resend")
    async def test_send_campaign_success(
        self, mock_resend_module, mock_budget, email_service
    ):
        """Test successful email sending"""
        email_service.enabled = True
        email_service.api_key = "test_key"
        mock_resend_module.Emails.send.return_value = {"id": "test_id"}
        mock_budget.return_value.check_and_increment.return_value = True

        result = await email_service.send_campaign_generated(
            to_email="test@example.com",
            user_name="Test User",
            campaign_data={
                "city": "jaipur",
                "festival": "diwali",
                "business_type": "jewelry",
            },
        )

        assert result is True
        mock_resend_module.Emails.send.assert_called_once()

    @pytest.mark.asyncio
    @patch("backend.services.email_service.get_budget_manager")
    @patch("backend.services.email_service.resend")
    async def test_send_campaign_failure(
        self, mock_resend_module, mock_budget, email_service
    ):
        """Test email sending failure"""
        email_service.enabled = True
        email_service.api_key = "test_key"
        mock_resend_module.Emails.send.side_effect = Exception("API Error")
        mock_budget.return_value.check_and_increment.return_value = True

        result = await email_service.send_campaign_generated(
            to_email="test@example.com",
            user_name="Test User",
            campaign_data={
                "city": "jaipur",
                "festival": "diwali",
                "business_type": "jewelry",
            },
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_send_weekly_report_disabled(self, email_service):
        """Test weekly report skipped when disabled"""
        email_service.enabled = False

        result = await email_service.send_weekly_report(
            to_email="test@example.com",
            user_name="Test User",
            stats={"total_campaigns": 10, "avg_roi": 2.5},
        )

        assert result is False

    @pytest.mark.asyncio
    @patch("backend.services.email_service.get_budget_manager")
    async def test_send_campaign_budget_limit_reached(self, mock_budget, email_service):
        """Test email skipped when budget limit reached (lines 39-40)."""
        email_service.enabled = True
        email_service.api_key = "test_key"
        mock_budget.return_value.check_and_increment.return_value = False

        result = await email_service.send_campaign_generated(
            to_email="test@example.com",
            user_name="Test User",
            campaign_data={
                "city": "jaipur",
                "festival": "diwali",
                "business_type": "jewelry",
            },
        )

        assert result is False
        mock_budget.return_value.check_and_increment.assert_called_once_with(
            "resend_emails"
        )

    @pytest.mark.asyncio
    @patch("backend.services.email_service.get_budget_manager")
    @patch("backend.services.email_service.resend", None)
    async def test_send_campaign_resend_not_installed(self, mock_budget, email_service):
        """Test email failure when resend package not installed (line 44)."""
        email_service.enabled = True
        email_service.api_key = "test_key"
        mock_budget.return_value.check_and_increment.return_value = True

        result = await email_service.send_campaign_generated(
            to_email="test@example.com",
            user_name="Test User",
            campaign_data={
                "city": "jaipur",
                "festival": "diwali",
                "business_type": "jewelry",
            },
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_send_weekly_report_no_api_key(self, email_service):
        """Test weekly report fails without API key."""
        email_service.enabled = True
        email_service.api_key = ""

        result = await email_service.send_weekly_report(
            to_email="test@example.com",
            user_name="Test User",
            stats={"total_campaigns": 10, "avg_roi": 2.5},
        )

        assert result is False

    @pytest.mark.asyncio
    @patch("backend.services.email_service.resend")
    async def test_send_weekly_report_success(self, mock_resend_module, email_service):
        """Test successful weekly report sending (lines 96-136)."""
        email_service.enabled = True
        email_service.api_key = "test_key"
        mock_resend_module.Emails.send.return_value = {"id": "weekly_report_id"}

        result = await email_service.send_weekly_report(
            to_email="test@example.com",
            user_name="Test User",
            stats={"total_campaigns": 10, "avg_roi": 2.5},
        )

        assert result is True
        mock_resend_module.Emails.send.assert_called_once()
        # Verify email content includes stats
        call_args = mock_resend_module.Emails.send.call_args[0][0]
        assert call_args["to"] == "test@example.com"
        assert call_args["subject"] == "Your Weekly BharatMarket AI Report"

    @pytest.mark.asyncio
    @patch("backend.services.email_service.resend")
    async def test_send_weekly_report_failure(self, mock_resend_module, email_service):
        """Test weekly report sending failure (lines 134-136)."""
        email_service.enabled = True
        email_service.api_key = "test_key"
        mock_resend_module.Emails.send.side_effect = Exception("API Error")

        result = await email_service.send_weekly_report(
            to_email="test@example.com",
            user_name="Test User",
            stats={"total_campaigns": 10, "avg_roi": 2.5},
        )

        assert result is False

    @pytest.mark.asyncio
    @patch("backend.services.email_service.resend", None)
    async def test_send_weekly_report_resend_not_installed(self, email_service):
        """Test weekly report failure when resend not installed."""
        email_service.enabled = True
        email_service.api_key = "test_key"

        result = await email_service.send_weekly_report(
            to_email="test@example.com",
            user_name="Test User",
            stats={"total_campaigns": 10, "avg_roi": 2.5},
        )

        assert result is False


# AsyncMock helper for compatibility
class AsyncMock(MagicMock):
    async def __call__(self, *args, **kwargs):
        return super(AsyncMock, self).__call__(*args, **kwargs)

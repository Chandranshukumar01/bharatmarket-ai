"""
Unit Tests: Email Service - Transactional email notifications

Tests for EmailService with mocked Resend API and settings.

BEHAVIORS COVERED:
- email/send_campaign_generated
- email/send_weekly_report
- email/disabled_when_no_api_key
- email/budget_limit_check
- email/singleton_instance
"""

import pytest
from unittest import mock
from unittest.mock import AsyncMock


class TestEmailServiceUnit:
    """Unit tests with mocked external dependencies."""

    @pytest.fixture
    def mock_settings(self):
        """Mock settings with email enabled."""
        settings = mock.MagicMock()
        settings.enable_email_notifications = True
        settings.resend_api_key = "test_api_key_123"
        return settings

    @pytest.fixture
    def service(self, mock_settings):
        """Create EmailService with mocked dependencies."""
        with mock.patch(
            "apps.backend.domain.communication.email.get_settings",
            return_value=mock_settings,
        ):
            with mock.patch(
                "apps.backend.domain.communication.email.get_budget_manager"
            ) as mock_budget:
                # Budget manager allows sending (async method)
                mock_budget.return_value.check_and_increment = AsyncMock(return_value=True)
                
                from apps.backend.domain.communication.email import EmailService
                svc = EmailService()
                svc._mock_budget = mock_budget
                yield svc

    @pytest.fixture
    def sample_campaign(self):
        """Sample campaign data."""
        return {
            "city": "delhi",
            "festival": "diwali",
            "business_type": "retail",
        }

    # ==========================================================================
    # SEND CAMPAIGN GENERATED TESTS
    # ==========================================================================

    @pytest.mark.asyncio
    async def test_send_campaign_generated_success(self, service, sample_campaign):
        """
        BEHAVIOR_ID: EMAIL_001
        BEHAVIOR: Send campaign generation email successfully.
        """
        with mock.patch(
            "apps.backend.domain.communication.email.resend",
            new=mock.MagicMock(),
        ) as mock_resend:
            mock_resend.Emails = mock.MagicMock()
            mock_resend.Emails.send = mock.MagicMock(return_value={"id": "email_123"})

            result = await service.send_campaign_generated(
                to_email="user@example.com",
                user_name="Test User",
                campaign_data=sample_campaign,
            )

            assert result is True
            mock_resend.Emails.send.assert_called_once()

    @pytest.mark.asyncio
    async def test_send_campaign_disabled(self, mock_settings, sample_campaign):
        """
        BEHAVIOR_ID: EMAIL_002
        BEHAVIOR: Email not sent when notifications disabled.
        """
        mock_settings.enable_email_notifications = False
        mock_settings.resend_api_key = "test_key"

        with mock.patch(
            "apps.backend.domain.communication.email.get_settings",
            return_value=mock_settings,
        ):
            from apps.backend.domain.communication.email import EmailService
            service = EmailService()

            result = await service.send_campaign_generated(
                to_email="user@example.com",
                user_name="Test User",
                campaign_data=sample_campaign,
            )

            assert result is False

    @pytest.mark.asyncio
    async def test_send_campaign_no_api_key(self, mock_settings, sample_campaign):
        """
        BEHAVIOR_ID: EMAIL_003
        BEHAVIOR: Email not sent when no API key configured.
        """
        mock_settings.enable_email_notifications = True
        mock_settings.resend_api_key = None

        with mock.patch(
            "apps.backend.domain.communication.email.get_settings",
            return_value=mock_settings,
        ):
            from apps.backend.domain.communication.email import EmailService
            service = EmailService()

            result = await service.send_campaign_generated(
                to_email="user@example.com",
                user_name="Test User",
                campaign_data=sample_campaign,
            )

            assert result is False

    @pytest.mark.asyncio
    async def test_send_campaign_budget_limit_reached(self, service, sample_campaign):
        """Email not sent when budget limit reached."""
        service._mock_budget.return_value.check_and_increment.return_value = False

        result = await service.send_campaign_generated(
            to_email="user@example.com",
            user_name="Test User",
            campaign_data=sample_campaign,
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_send_campaign_resend_error(self, service, sample_campaign):
        """Handle Resend API errors gracefully."""
        with mock.patch(
            "apps.backend.domain.communication.email.resend",
            new=mock.MagicMock(),
        ) as mock_resend:
            mock_resend.Emails = mock.MagicMock()
            mock_resend.Emails.send = mock.MagicMock(side_effect=Exception("API Error"))

            result = await service.send_campaign_generated(
                to_email="user@example.com",
                user_name="Test User",
                campaign_data=sample_campaign,
            )

            assert result is False

    @pytest.mark.asyncio
    async def test_send_campaign_resend_not_installed(self, service, sample_campaign):
        """Handle missing resend package gracefully."""
        with mock.patch(
            "apps.backend.domain.communication.email.resend",
            new=None,
        ):
            result = await service.send_campaign_generated(
                to_email="user@example.com",
                user_name="Test User",
                campaign_data=sample_campaign,
            )

            assert result is False

    # ==========================================================================
    # SEND WEEKLY REPORT TESTS
    # ==========================================================================

    @pytest.mark.asyncio
    async def test_send_weekly_report_success(self, service):
        """Send weekly report email successfully."""
        with mock.patch(
            "apps.backend.domain.communication.email.resend",
            new=mock.MagicMock(),
        ) as mock_resend:
            mock_resend.Emails = mock.MagicMock()
            mock_resend.Emails.send = mock.MagicMock(return_value={"id": "email_456"})

            stats = {"total_campaigns": 10, "avg_roi": 2.5}

            result = await service.send_weekly_report(
                to_email="user@example.com",
                user_name="Test User",
                stats=stats,
            )

            assert result is True
            mock_resend.Emails.send.assert_called_once()

    @pytest.mark.asyncio
    async def test_send_weekly_report_disabled(self, mock_settings):
        """Weekly report not sent when disabled."""
        mock_settings.enable_email_notifications = False

        with mock.patch(
            "apps.backend.domain.communication.email.get_settings",
            return_value=mock_settings,
        ):
            from apps.backend.domain.communication.email import EmailService
            service = EmailService()

            stats = {"total_campaigns": 10, "avg_roi": 2.5}

            result = await service.send_weekly_report(
                to_email="user@example.com",
                user_name="Test User",
                stats=stats,
            )

            assert result is False

    @pytest.mark.asyncio
    async def test_send_weekly_report_error(self, service):
        """Handle errors in weekly report sending."""
        with mock.patch(
            "apps.backend.domain.communication.email.resend",
            new=mock.MagicMock(),
        ) as mock_resend:
            mock_resend.Emails = mock.MagicMock()
            mock_resend.Emails.send = mock.MagicMock(side_effect=Exception("Send failed"))

            stats = {"total_campaigns": 10}

            result = await service.send_weekly_report(
                to_email="user@example.com",
                user_name="Test User",
                stats=stats,
            )

            assert result is False

    # ==========================================================================
    # SERVICE CONFIGURATION TESTS
    # ==========================================================================

    def test_service_configuration(self, mock_settings):
        """
        BEHAVIOR_ID: COMM_013
        BEHAVIOR: BEHAVIOR_ID: COMM_007
        """
        mock_settings.enable_email_notifications = True
        mock_settings.resend_api_key = "my_api_key"

        with mock.patch(
            "apps.backend.domain.communication.email.get_settings",
            return_value=mock_settings,
        ):
            from apps.backend.domain.communication.email import EmailService
            service = EmailService()

            assert service.enabled is True
            assert service.api_key == "my_api_key"
            assert service.from_email == "noreply@bharatmarket.ai"

    # ==========================================================================
    # SINGLETON TESTS
    # ==========================================================================

    def test_get_email_service_singleton(self):
        """
        BEHAVIOR_ID: COMM_014
        BEHAVIOR: BEHAVIOR_ID: COMM_008
        """
        from apps.backend.domain.communication.email import (
            get_email_service,
            _email_service,
            EmailService,
        )

        # Reset singleton for test
        import apps.backend.domain.communication.email as email_module
        email_module._email_service = None

        service1 = get_email_service()
        service2 = get_email_service()

        assert service1 is service2
        assert isinstance(service1, EmailService)

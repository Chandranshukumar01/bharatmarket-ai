"""Integration Test: Campaign Send Flow

FLOW: Campaign Generated → Email Triggered → Budget Check → Send
DEPENDENCIES: Mocked Resend API, Mocked Budget Manager
"""

import pytest

pytestmark = pytest.mark.integration


class TestCampaignSendFlow:
    """Campaign email sending pipeline flow."""

    @pytest.mark.asyncio
    async def test_flow__campaign_generated__email_sent(self, email_service, mock_resend, mock_budget_manager, sample_campaign_data):
        """
        BEHAVIOR_ID: EMAIL_SEND_001
        BEHAVIOR: Campaign generated triggers email send
        """
        email_service.enabled = True
        email_service.api_key = "test-api-key"
        
        result = await email_service.send_campaign_generated(
            to_email="test@example.com",
            user_name="Test User",
            campaign_data=sample_campaign_data,
        )
        
        assert result is True
        mock_budget_manager.check_and_increment.assert_called_once_with("resend_emails")
        mock_resend.Emails.send.assert_called_once()

    @pytest.mark.asyncio
    async def test_flow__various_cities__email_content_correct(self, email_service, mock_resend, mock_budget_manager):
        """
        BEHAVIOR_ID: EMAIL_SEND_002
        BEHAVIOR: Email content varies correctly by city/festival
        """
        test_cases = [
            {"city": "delhi", "festival": "holi", "business_type": "food"},
            {"city": "bangalore", "festival": "christmas", "business_type": "tech"},
            {"city": "chennai", "festival": "pongal", "business_type": "retail"},
        ]
        
        for campaign_data in test_cases:
            service = email_service
            service.enabled = True
            service.api_key = "test-api-key"
            
            mock_resend.Emails.send.reset_mock()
            mock_budget_manager.check_and_increment.reset_mock()
            
            await service.send_campaign_generated(
                to_email="test@example.com",
                user_name="Test User",
                campaign_data=campaign_data,
            )
            
            call_args = mock_resend.Emails.send.call_args[0][0]
            assert campaign_data["city"].title() in call_args["html"]

    @pytest.mark.asyncio
    async def test_flow__service_disabled__email_blocked(self, email_service, mock_resend, mock_budget_manager, sample_campaign_data):
        """
        BEHAVIOR_ID: EMAIL_SEND_003
        BEHAVIOR: Disabled service blocks email send
        """
        email_service.enabled = False
        email_service.api_key = "test-api-key"
        
        result = await email_service.send_campaign_generated(
            to_email="test@example.com",
            user_name="Test User",
            campaign_data=sample_campaign_data,
        )
        
        assert result is False
        mock_resend.Emails.send.assert_not_called()

    @pytest.mark.asyncio
    async def test_flow__no_api_key__email_blocked(self, email_service, mock_resend, mock_budget_manager, sample_campaign_data):
        """
        BEHAVIOR_ID: EMAIL_SEND_004
        BEHAVIOR: Missing API key blocks email send
        """
        email_service.enabled = True
        email_service.api_key = ""
        
        result = await email_service.send_campaign_generated(
            to_email="test@example.com",
            user_name="Test User",
            campaign_data=sample_campaign_data,
        )
        
        assert result is False
        mock_resend.Emails.send.assert_not_called()

    @pytest.mark.asyncio
    async def test_flow__budget_limit_reached__email_blocked(self, email_service, mock_resend, mock_budget_manager, sample_campaign_data):
        """
        BEHAVIOR_ID: EMAIL_SEND_005
        BEHAVIOR: Budget limit reached blocks email send
        """
        email_service.enabled = True
        email_service.api_key = "test-api-key"
        mock_budget_manager.check_and_increment.return_value = False
        
        result = await email_service.send_campaign_generated(
            to_email="test@example.com",
            user_name="Test User",
            campaign_data=sample_campaign_data,
        )
        
        assert result is False
        mock_resend.Emails.send.assert_not_called()

"""Targeted coverage for email_service.py."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from backend.services.email_service import EmailService, get_email_service


class TestEmailServiceCoverage:

    @pytest.mark.asyncio
    async def test_send_campaign_generated_success(self):
        service = EmailService()
        service.enabled = True
        service.api_key = "test_key"
        
        with patch("backend.services.email_service.res_Emails" if False else "backend.services.email_service.resend") as mock_resend, \
             patch("backend.services.email_service.get_budget_manager") as mock_bm:
            
            mock_bm.return_value.check_and_increment.return_value = True
            mock_resend.Emails.send.return_value = {"id": "123"}
            
            result = await service.send_campaign_generated(
                to_email="user@example.com",
                user_name="Test User",
                campaign_data={"city": "jaipur", "festival": "diwali", "business_type": "retail"}
            )
            assert result is True
            assert mock_resend.Emails.send.called

    @pytest.mark.asyncio
    async def test_send_campaign_generated_disabled(self):
        service = EmailService()
        service.enabled = False
        result = await service.send_campaign_generated("a@b.com", "User", {})
        assert result is False

    @pytest.mark.asyncio
    async def test_send_weekly_report_success(self):
        service = EmailService()
        service.enabled = True
        service.api_key = "test_key"
        
        with patch("backend.services.email_service.resend") as mock_resend:
            mock_resend.Emails.send.return_value = {"id": "456"}
            stats = {"total_campaigns": 5, "avg_roi": 3.5}
            
            result = await service.send_weekly_report("user@example.com", "Test User", stats)
            assert result is True

    @pytest.mark.asyncio
    async def test_send_weekly_report_no_api_key(self):
        service = EmailService()
        service.api_key = ""
        result = await service.send_weekly_report("a@b.com", "User", {})
        assert result is False

    def test_get_email_service_singleton(self):
        s1 = get_email_service()
        s2 = get_email_service()
        assert s1 is s2

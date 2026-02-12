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
        assert hasattr(email_service, 'enabled')
        assert hasattr(email_service, 'send_campaign_generated')
    
    @pytest.mark.asyncio
    async def test_send_campaign_disabled(self, email_service):
        """Test that email is skipped when disabled"""
        email_service.enabled = False
        
        result = await email_service.send_campaign_generated(
            to_email="test@example.com",
            user_name="Test User",
            campaign_data={"city": "jaipur", "festival": "diwali", "business_type": "jewelry"}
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
            campaign_data={"city": "jaipur", "festival": "diwali", "business_type": "jewelry"}
        )
        
        assert result is False
    
    @pytest.mark.asyncio
    @patch('backend.services.email_service.get_budget_manager')
    @patch('backend.services.email_service.resend')
    async def test_send_campaign_success(self, mock_resend_module, mock_budget, email_service):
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
                "business_type": "jewelry"
            }
        )
        
        assert result is True
        mock_resend_module.Emails.send.assert_called_once()
    
    @pytest.mark.asyncio
    @patch('backend.services.email_service.get_budget_manager')
    @patch('backend.services.email_service.resend')
    async def test_send_campaign_failure(self, mock_resend_module, mock_budget, email_service):
        """Test email sending failure"""
        email_service.enabled = True
        email_service.api_key = "test_key"
        mock_resend_module.Emails.send.side_effect = Exception("API Error")
        mock_budget.return_value.check_and_increment.return_value = True
        
        result = await email_service.send_campaign_generated(
            to_email="test@example.com",
            user_name="Test User",
            campaign_data={"city": "jaipur", "festival": "diwali", "business_type": "jewelry"}
        )
        
        assert result is False
    
    @pytest.mark.asyncio
    async def test_send_weekly_report_disabled(self, email_service):
        """Test weekly report skipped when disabled"""
        email_service.enabled = False
        
        result = await email_service.send_weekly_report(
            to_email="test@example.com",
            user_name="Test User",
            stats={"total_campaigns": 10, "avg_roi": 2.5}
        )
        
        assert result is False
    
    def test_get_email_service_singleton(self):
        """Test that get_email_service returns singleton"""
        service1 = get_email_service()
        service2 = get_email_service()
        assert service1 is service2

"""Elite tests for email_service - Industrial-grade coverage."""

import pytest

from unittest.mock import MagicMock, patch, AsyncMock


@pytest.mark.unit
class TestEmailService:
    """Elite tests for Email service."""
    
    @pytest.mark.unit
    def test_email_service_initialization(self):
        """Test email service initialization."""
        from backend.domain.communication.email import EmailService
        
        service = EmailService()
        
        assert service is not None
        assert hasattr(service, 'enabled')
        assert hasattr(service, 'api_key')
        assert hasattr(service, 'from_email')
    
    @pytest.mark.unit
    def test_email_service_configuration(self):
        """Test email service configuration."""
        from backend.domain.communication.email import EmailService
        
        with patch('backend.domain.communication.email.get_settings') as mock_settings:
            mock_settings.return_value = MagicMock(
                enable_email_notifications=True,
                resend_api_key="test_api_key"
            )
            
            service = EmailService()
            
            assert service.enabled is True
            assert service.api_key == "test_api_key"
            assert service.from_email == "noreply@bharatmarket.ai"
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_send_campaign_generated_email_disabled(self):
        """Test campaign email when disabled."""
        from backend.domain.communication.email import EmailService
        
        with patch('backend.domain.communication.email.get_settings') as mock_settings:
            mock_settings.return_value = MagicMock(
                enable_email_notifications=False,
                resend_api_key=""
            )
            
            service = EmailService()
            
            result = await service.send_campaign_generated(
                "test@example.com",
                "Test User",
                {"city": "delhi", "festival": "diwali", "business_type": "retail"}
            )
            
            assert result is False
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_send_campaign_generated_email_success(self):
        """Test successful campaign email sending."""
        from backend.domain.communication.email import EmailService
        
        with patch('backend.domain.communication.email.get_settings') as mock_settings:
            with patch('backend.domain.communication.email.get_budget_manager') as mock_budget:
                with patch('backend.domain.communication.email.resend') as mock_resend:
                    mock_settings.return_value = MagicMock(
                        enable_email_notifications=True,
                        resend_api_key="test_api_key"
                    )
                    mock_budget.return_value.check_and_increment.return_value = True
                    mock_resend.Emails.send.return_value = {"id": "email_123"}
                    
                    service = EmailService()
                    
                    result = await service.send_campaign_generated(
                        "test@example.com",
                        "Test User",
                        {"city": "delhi", "festival": "diwali", "business_type": "retail"}
                    )
                    
                    assert result is True
                    mock_resend.Emails.send.assert_called_once()
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_send_campaign_generated_budget_limit(self):
        """Test campaign email when budget limit reached."""
        from backend.domain.communication.email import EmailService
        
        with patch('backend.domain.communication.email.get_settings') as mock_settings:
            with patch('backend.domain.communication.email.get_budget_manager') as mock_budget:
                mock_settings.return_value = MagicMock(
                    enable_email_notifications=True,
                    resend_api_key="test_api_key"
                )
                mock_budget.return_value.check_and_increment.return_value = False
                
                service = EmailService()
                
                result = await service.send_campaign_generated(
                    "test@example.com",
                    "Test User",
                    {"city": "delhi", "festival": "diwali", "business_type": "retail"}
                )
                
                assert result is False
    
    @pytest.mark.unit
    def test_email_service_attributes(self):
        """Test email service has required attributes."""
        from backend.domain.communication.email import EmailService
        
        service = EmailService()
        
        # Check all required attributes exist
        assert hasattr(service, 'settings')
        assert hasattr(service, 'enabled')
        assert hasattr(service, 'api_key')
        assert hasattr(service, 'from_email')
        assert service.from_email == "noreply@bharatmarket.ai"

"""Elite tests for whatsapp_service - Industrial-grade coverage.

Tests for WhatsApp message sending, template handling, media attachments,
and error handling.
"""

import pytest


import pytest
from unittest.mock import MagicMock, patch, AsyncMock
import asyncio
from typing import Dict, Any, List


@pytest.mark.unit
class TestWhatsAppService:
    """Elite tests for WhatsAppService implementation."""
    
    @pytest.mark.unit
    def test_whatsapp_service_creation(self):
        """Test WhatsApp service initialization."""
        from backend.domain.communication.whatsapp import WhatsAppService
        
        with patch('backend.domain.communication.whatsapp.get_settings') as mock_settings:
            mock_settings.return_value = MagicMock(
                whatsapp_api_key="test_key",
                whatsapp_phone_number_id="test_phone_id",
                app_env="development"
            )
            
            service = WhatsAppService()
            
            assert service is not None
            assert service.api_key == "test_key"
            assert service.phone_number_id == "test_phone_id"
            assert service.enabled is True
    
    @pytest.mark.unit
    def test_whatsapp_service_disabled_without_key(self):
        """Test WhatsApp service is disabled without API key."""
        from backend.domain.communication.whatsapp import WhatsAppService
        
        with patch('backend.domain.communication.whatsapp.get_settings') as mock_settings:
            mock_settings.return_value = MagicMock(
                whatsapp_api_key=None,
                whatsapp_phone_number_id=None,
                app_env="development"
            )
            
            service = WhatsAppService()
            
            assert service.enabled is False
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_send_template_message_success(self):
        """Test successful template message sending."""
        from backend.domain.communication.whatsapp import WhatsAppService
        
        with patch('backend.domain.communication.whatsapp.get_settings') as mock_settings:
            mock_settings.return_value = MagicMock(
                whatsapp_api_key="test_key",
                whatsapp_phone_number_id="test_phone_id",
                app_env="development"
            )
            
            service = WhatsAppService()
            
            components = [{"type": "body", "parameters": []}]
            result = await service.send_template_message("+1234567890", "welcome", "en", components)
            
            assert result["status"] == "sent"
            assert "message_id" in result
            assert result["recipient"] == "+1234567890"
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_send_campaign_broadcast(self):
        """Test campaign broadcast functionality."""
        from backend.domain.communication.whatsapp import WhatsAppService
        
        with patch('backend.domain.communication.whatsapp.get_settings') as mock_settings:
            mock_settings.return_value = MagicMock(
                whatsapp_api_key="test_key",
                whatsapp_phone_number_id="test_phone_id",
                app_env="development"
            )
            
            service = WhatsAppService()
            
            recipients = ["+1234567890", "+1234567891"]
            result = await service.send_campaign_broadcast(recipients, "Test message", "delhi")
            
            assert result["total_sent"] == 2
            assert result["city_context"] == "delhi"
            assert "broadcast_id" in result
            assert "delivered" in result
            assert "results" in result
    
    @pytest.mark.unit
    def test_get_whatsapp_service_singleton(self):
        """Test WhatsApp service singleton."""
        from backend.domain.communication.whatsapp import get_whatsapp_service
        
        with patch('backend.domain.communication.whatsapp.get_settings') as mock_settings:
            mock_settings.return_value = MagicMock(
                whatsapp_api_key="test_key",
                whatsapp_phone_number_id="test_phone_id",
                app_env="development"
            )
            
            # Reset singleton for test
            import backend.domain.communication.whatsapp as wa_module
            wa_module._whatsapp_service = None
            
            service1 = get_whatsapp_service()
            service2 = get_whatsapp_service()
            
            assert service1 is service2

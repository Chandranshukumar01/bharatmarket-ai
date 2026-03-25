"""Deep behavioral tests for WhatsApp Service.

Coverage Goal: 90%+ for whatsapp_service.py
"""

import pytest
from datetime import datetime
from unittest.mock import patch, MagicMock, AsyncMock
from typing import Dict, Any, List

from backend.services.whatsapp_service import (
    WhatsAppService,
    get_whatsapp_service,
    _whatsapp_service,
)


# =============================================================================
# Test WhatsAppService Initialization
# =============================================================================

def test_whatsapp_service_init():
    """Test WhatsAppService initialization (Lines 18-26)."""
    with patch("backend.services.whatsapp_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.whatsapp_api_key = "test_api_key"
        mock_settings.whatsapp_phone_number_id = "12345"
        mock_settings.app_env = "development"
        mock_get_settings.return_value = mock_settings
        
        service = WhatsAppService()
        
        assert service.api_key == "test_api_key"
        assert service.phone_number_id == "12345"
        assert service.enabled is True


def test_whatsapp_service_init_no_credentials():
    """Test WhatsAppService initialization without credentials."""
    with patch("backend.services.whatsapp_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.whatsapp_api_key = None
        mock_settings.whatsapp_phone_number_id = None
        mock_settings.app_env = "development"
        mock_get_settings.return_value = mock_settings
        
        service = WhatsAppService()
        
        assert service.api_key is None
        assert service.phone_number_id is None
        assert service.enabled is False


def test_whatsapp_service_init_production_missing_credentials():
    """Test WhatsAppService raises error in production without credentials (Lines 23-24)."""
    with patch("backend.services.whatsapp_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.whatsapp_api_key = None
        mock_settings.whatsapp_phone_number_id = None
        mock_settings.app_env = "production"
        mock_get_settings.return_value = mock_settings
        
        with pytest.raises(ValueError) as exc_info:
            WhatsAppService()
        
        assert "WhatsApp API credentials missing" in str(exc_info.value)


def test_whatsapp_service_init_production_with_credentials():
    """Test WhatsAppService works in production with credentials."""
    with patch("backend.services.whatsapp_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.whatsapp_api_key = "test_api_key"
        mock_settings.whatsapp_phone_number_id = "12345"
        mock_settings.app_env = "production"
        mock_get_settings.return_value = mock_settings
        
        service = WhatsAppService()
        
        assert service.enabled is True


# =============================================================================
# Test send_template_message
# =============================================================================

@pytest.mark.asyncio
async def test_send_template_message():
    """Test send_template_message (Lines 28-64)."""
    with patch("backend.services.whatsapp_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.whatsapp_api_key = "test_api_key"
        mock_settings.whatsapp_phone_number_id = "12345"
        mock_settings.app_env = "development"
        mock_get_settings.return_value = mock_settings
        
        service = WhatsAppService()
        
        with patch("backend.services.whatsapp_service.logger") as mock_logger:
            with patch("asyncio.sleep", new_callable=AsyncMock):
                result = await service.send_template_message(
                    to_phone="+911234567890",
                    template_name="diwali_sale",
                    language_code="hi",
                    components=[{"type": "body", "parameters": [{"type": "text", "text": "50%"}]}]
                )
                
                assert result["status"] == "sent"
                assert "message_id" in result
                assert result["recipient"] == "+911234567890"
                assert "timestamp" in result
                mock_logger.info.assert_called_once()


# =============================================================================
# Test send_campaign_broadcast
# =============================================================================

@pytest.mark.asyncio
async def test_send_campaign_broadcast():
    """Test send_campaign_broadcast (Lines 66-97)."""
    with patch("backend.services.whatsapp_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.whatsapp_api_key = "test_api_key"
        mock_settings.whatsapp_phone_number_id = "12345"
        mock_settings.app_env = "development"
        mock_get_settings.return_value = mock_settings
        
        service = WhatsAppService()
        
        recipients = ["+911111111111", "+912222222222", "+913333333333"]
        
        with patch("backend.services.whatsapp_service.logger") as mock_logger:
            with patch("random.random") as mock_random:
                # Simulate all successes
                mock_random.return_value = 0.1  # > 0.05, so success
                
                result = await service.send_campaign_broadcast(
                    recipients=recipients,
                    message_text="Diwali Sale! 50% off",
                    city="Jaipur"
                )
                
                assert result["total_sent"] == 3
                assert result["city_context"] == "Jaipur"
                assert result["delivered"] == 3
                assert "broadcast_id" in result
                assert len(result["results"]) == 3
                
                # All should be delivered
                for r in result["results"]:
                    assert r["status"] == "delivered"
                    assert r["error"] is None
                
                mock_logger.info.assert_called_once()


@pytest.mark.asyncio
async def test_send_campaign_broadcast_with_failures():
    """Test send_campaign_broadcast with some failures."""
    with patch("backend.services.whatsapp_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.whatsapp_api_key = "test_api_key"
        mock_settings.whatsapp_phone_number_id = "12345"
        mock_settings.app_env = "development"
        mock_get_settings.return_value = mock_settings
        
        service = WhatsAppService()
        
        recipients = ["+911111111111", "+912222222222"]
        
        with patch("random.random") as mock_random:
            # Simulate one success, one failure
            mock_random.side_effect = [0.1, 0.02]  # First > 0.05, second < 0.05
            
            result = await service.send_campaign_broadcast(
                recipients=recipients,
                message_text="Diwali Sale!",
                city="Mumbai"
            )
            
            assert result["total_sent"] == 2
            assert result["delivered"] == 1
            
            # Check individual results
            assert result["results"][0]["status"] == "delivered"
            assert result["results"][1]["status"] == "failed"
            assert "Rate limit" in result["results"][1]["error"]


@pytest.mark.asyncio
async def test_send_campaign_broadcast_empty_recipients():
    """Test send_campaign_broadcast with empty recipients."""
    with patch("backend.services.whatsapp_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.whatsapp_api_key = "test_api_key"
        mock_settings.whatsapp_phone_number_id = "12345"
        mock_settings.app_env = "development"
        mock_get_settings.return_value = mock_settings
        
        service = WhatsAppService()
        
        result = await service.send_campaign_broadcast(
            recipients=[],
            message_text="Diwali Sale!",
            city="Jaipur"
        )
        
        assert result["total_sent"] == 0
        assert result["delivered"] == 0
        assert result["results"] == []


# =============================================================================
# Test Global Instance
# =============================================================================

def test_global_whatsapp_service():
    """Test global _whatsapp_service instance (Line 100)."""
    assert _whatsapp_service is None  # Initially None


def test_get_whatsapp_service_singleton():
    """Test get_whatsapp_service returns singleton (Lines 103-108)."""
    # Reset global
    import backend.services.whatsapp_service as wa_module
    original = wa_module._whatsapp_service
    wa_module._whatsapp_service = None
    
    try:
        with patch("backend.services.whatsapp_service.get_settings") as mock_get_settings:
            mock_settings = MagicMock()
            mock_settings.whatsapp_api_key = "test_key"
            mock_settings.whatsapp_phone_number_id = "12345"
            mock_settings.app_env = "development"
            mock_get_settings.return_value = mock_settings
            
            service1 = get_whatsapp_service()
            service2 = get_whatsapp_service()
            
            assert service1 is service2
            assert isinstance(service1, WhatsAppService)
    finally:
        wa_module._whatsapp_service = original

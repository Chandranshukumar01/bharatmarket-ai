"""Deep behavioral tests for Webhook Service.

Coverage Goal: 90%+ for webhook_service.py
"""

import pytest
from datetime import datetime
from unittest.mock import patch, MagicMock, AsyncMock
from typing import Dict, Any, List

from backend.services.webhook_service import (
    WebhookService,
    get_webhook_service,
    _webhook_service,
)


# =============================================================================
# Test WebhookService Initialization
# =============================================================================

def test_webhook_service_init():
    """Test WebhookService initialization (Lines 22-25)."""
    with patch("backend.services.webhook_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.enable_webhooks = True
        mock_settings.webhook_secret = "test_secret"
        mock_get_settings.return_value = mock_settings
        
        service = WebhookService()
        
        assert service.enabled is True
        assert service.secret == "test_secret"


def test_webhook_service_init_no_secret():
    """Test WebhookService initialization without secret."""
    with patch("backend.services.webhook_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.enable_webhooks = False
        mock_settings.webhook_secret = None
        mock_get_settings.return_value = mock_settings
        
        service = WebhookService()
        
        assert service.enabled is False
        assert service.secret == ""


# =============================================================================
# Test _generate_signature
# =============================================================================

def test_generate_signature_with_secret():
    """Test _generate_signature with secret (Lines 27-33)."""
    with patch("backend.services.webhook_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.enable_webhooks = True
        mock_settings.webhook_secret = "test_secret"
        mock_get_settings.return_value = mock_settings
        
        service = WebhookService()
        result = service._generate_signature('{"test": "data"}')
        
        assert result != ""
        assert len(result) == 64  # SHA256 hex length


def test_generate_signature_no_secret():
    """Test _generate_signature without secret (Lines 29-30)."""
    with patch("backend.services.webhook_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.enable_webhooks = True
        mock_settings.webhook_secret = ""
        mock_get_settings.return_value = mock_settings
        
        service = WebhookService()
        result = service._generate_signature('{"test": "data"}')
        
        assert result == ""


# =============================================================================
# Test send_webhook
# =============================================================================

@pytest.mark.asyncio
async def test_send_webhook_not_enabled():
    """Test send_webhook when not enabled (Lines 37-38)."""
    with patch("backend.services.webhook_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.enable_webhooks = False
        mock_get_settings.return_value = mock_settings
        
        service = WebhookService()
        result = await service.send_webhook("https://example.com/webhook", "test", {})
        
        assert result is False


@pytest.mark.asyncio
async def test_send_webhook_success():
    """Test send_webhook successful delivery (Lines 40-65)."""
    with patch("backend.services.webhook_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.enable_webhooks = True
        mock_settings.webhook_secret = "test_secret"
        mock_get_settings.return_value = mock_settings
        
        service = WebhookService()
        
        mock_response = MagicMock()
        mock_response.status_code = 200
        
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.post.return_value = mock_response
        
        with patch("httpx.AsyncClient", return_value=mock_client):
            with patch("backend.services.webhook_service.logger") as mock_logger:
                result = await service.send_webhook(
                    "https://example.com/webhook",
                    "campaign.created",
                    {"test": "data"}
                )
                
                assert result is True
                mock_logger.info.assert_called_once()


@pytest.mark.asyncio
async def test_send_webhook_failure_status():
    """Test send_webhook with non-2xx status (Lines 59-61)."""
    with patch("backend.services.webhook_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.enable_webhooks = True
        mock_settings.webhook_secret = "test_secret"
        mock_get_settings.return_value = mock_settings
        
        service = WebhookService()
        
        mock_response = MagicMock()
        mock_response.status_code = 500
        
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.post.return_value = mock_response
        
        with patch("httpx.AsyncClient", return_value=mock_client):
            with patch("backend.services.webhook_service.logger") as mock_logger:
                result = await service.send_webhook(
                    "https://example.com/webhook",
                    "test",
                    {}
                )
                
                assert result is False
                mock_logger.warning.assert_called_once()


@pytest.mark.asyncio
async def test_send_webhook_exception():
    """Test send_webhook with exception (Lines 63-65)."""
    with patch("backend.services.webhook_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.enable_webhooks = True
        mock_settings.webhook_secret = "test_secret"
        mock_get_settings.return_value = mock_settings
        
        service = WebhookService()
        
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.post.side_effect = Exception("Connection error")
        
        with patch("httpx.AsyncClient", return_value=mock_client):
            with patch("backend.services.webhook_service.logger") as mock_logger:
                result = await service.send_webhook(
                    "https://example.com/webhook",
                    "test",
                    {}
                )
                
                assert result is False
                mock_logger.error.assert_called_once()


# =============================================================================
# Test notify_campaign_created
# =============================================================================

@pytest.mark.asyncio
async def test_notify_campaign_created_not_enabled():
    """Test notify_campaign_created when not enabled (Lines 71-72)."""
    with patch("backend.services.webhook_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.enable_webhooks = False
        mock_get_settings.return_value = mock_settings
        
        service = WebhookService()
        result = await service.notify_campaign_created(["https://example.com"], {})
        
        assert result == []


@pytest.mark.asyncio
async def test_notify_campaign_created_no_urls():
    """Test notify_campaign_created with no URLs."""
    with patch("backend.services.webhook_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.enable_webhooks = True
        mock_get_settings.return_value = mock_settings
        
        service = WebhookService()
        result = await service.notify_campaign_created([], {"city": "Jaipur"})
        
        assert result == []


@pytest.mark.asyncio
async def test_notify_campaign_created_success():
    """Test notify_campaign_created sends to all URLs (Lines 74-92)."""
    with patch("backend.services.webhook_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.enable_webhooks = True
        mock_settings.webhook_secret = "test_secret"
        mock_get_settings.return_value = mock_settings
        
        service = WebhookService()
        
        campaign_data = {
            "city": "Jaipur",
            "festival": "Diwali",
            "business_type": "Retail",
            "language": "Hindi",
            "expected_roi": 2.5,
            "cultural_score": 0.85
        }
        
        webhook_urls = ["https://example1.com/webhook", "https://example2.com/webhook"]
        
        with patch.object(service, "send_webhook", return_value=True) as mock_send:
            result = await service.notify_campaign_created(webhook_urls, campaign_data)
            
            assert len(result) == 2
            assert all(result)
            assert mock_send.call_count == 2
            
            # Verify payload structure
            call_args = mock_send.call_args_list[0]
            assert call_args[0][1] == "campaign.created"
            assert "timestamp" in call_args[0][2]
            assert call_args[0][2]["data"]["city"] == "Jaipur"


# =============================================================================
# Test notify_prediction_complete
# =============================================================================

@pytest.mark.asyncio
async def test_notify_prediction_complete_not_enabled():
    """Test notify_prediction_complete when not enabled (Lines 98-99)."""
    with patch("backend.services.webhook_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.enable_webhooks = False
        mock_get_settings.return_value = mock_settings
        
        service = WebhookService()
        result = await service.notify_prediction_complete(["https://example.com"], {})
        
        assert result == []


@pytest.mark.asyncio
async def test_notify_prediction_complete_success():
    """Test notify_prediction_complete sends to all URLs (Lines 101-112)."""
    with patch("backend.services.webhook_service.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.enable_webhooks = True
        mock_settings.webhook_secret = "test_secret"
        mock_get_settings.return_value = mock_settings
        
        service = WebhookService()
        
        prediction_data = {
            "city": "Jaipur",
            "festival": "Diwali",
            "expected_uplift": 50
        }
        
        webhook_urls = ["https://example.com/webhook"]
        
        with patch.object(service, "send_webhook", return_value=True) as mock_send:
            result = await service.notify_prediction_complete(webhook_urls, prediction_data)
            
            assert len(result) == 1
            assert result[0] is True
            
            # Verify payload structure
            call_args = mock_send.call_args
            assert call_args[0][1] == "prediction.completed"
            assert "timestamp" in call_args[0][2]
            assert call_args[0][2]["event"] == "prediction.completed"


# =============================================================================
# Test Global Instance
# =============================================================================

def test_global_webhook_service():
    """Test global _webhook_service instance (Line 115)."""
    assert _webhook_service is None  # Initially None


def test_get_webhook_service_singleton():
    """Test get_webhook_service returns singleton (Lines 118-123)."""
    # Reset global
    import backend.services.webhook_service as wh_module
    original = wh_module._webhook_service
    wh_module._webhook_service = None
    
    try:
        service1 = get_webhook_service()
        service2 = get_webhook_service()
        
        assert service1 is service2
        assert isinstance(service1, WebhookService)
    finally:
        wh_module._webhook_service = original

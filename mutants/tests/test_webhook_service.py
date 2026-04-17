"""
Tests for Webhook Service
"""

import pytest
import json
import hmac
import hashlib
from unittest.mock import patch, AsyncMock

from backend.services.webhook_service import WebhookService, get_webhook_service


@pytest.fixture
def webhook_service():
    service = WebhookService()
    service.secret = "test_secret"
    return service


class TestWebhookService:
    
    def test_webhook_service_initialization(self, webhook_service):
        assert webhook_service is not None
        assert hasattr(webhook_service, 'send_webhook')
        assert webhook_service.secret == "test_secret"
    
    def test_generate_signature(self, webhook_service):
        """Test HMAC signature generation"""
        payload = '{"test": "data"}'
        signature = webhook_service._generate_signature(payload)
        
        expected = hmac.new(
            "test_secret".encode(),
            payload.encode(),
            hashlib.sha256
        ).hexdigest()
        
        assert signature == expected
    
    def test_generate_signature_no_secret(self):
        """Test signature with no secret"""
        service = WebhookService()
        service.secret = ""
        signature = service._generate_signature("test")
        assert signature == ""
    
    @pytest.mark.asyncio
    async def test_send_webhook_disabled(self, webhook_service):
        """Test webhook skipped when disabled"""
        webhook_service.enabled = False
        
        result = await webhook_service.send_webhook(
            url="https://example.com/webhook",
            event="test.event",
            payload={"data": "test"}
        )
        
        assert result is False
    
    @pytest.mark.asyncio
    @patch('backend.services.webhook_service.httpx.AsyncClient')
    async def test_send_webhook_success(self, mock_client, webhook_service):
        """Test successful webhook delivery"""
        webhook_service.enabled = True
        
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
        
        result = await webhook_service.send_webhook(
            url="https://example.com/webhook",
            event="campaign.created",
            payload={"city": "jaipur", "festival": "diwali"}
        )
        
        assert result is True
    
    @pytest.mark.asyncio
    @patch('backend.services.webhook_service.httpx.AsyncClient')
    async def test_send_webhook_failure_status(self, mock_client, webhook_service):
        """Test webhook with non-2xx status"""
        webhook_service.enabled = True
        
        mock_response = AsyncMock()
        mock_response.status_code = 500
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
        
        result = await webhook_service.send_webhook(
            url="https://example.com/webhook",
            event="test.event",
            payload={"data": "test"}
        )
        
        assert result is False
    
    @pytest.mark.asyncio
    @patch('backend.services.webhook_service.httpx.AsyncClient')
    async def test_send_webhook_exception(self, mock_client, webhook_service):
        """Test webhook with exception"""
        webhook_service.enabled = True
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(side_effect=Exception("Connection error"))
        
        result = await webhook_service.send_webhook(
            url="https://example.com/webhook",
            event="test.event",
            payload={"data": "test"}
        )
        
        assert result is False
    
    @pytest.mark.asyncio
    async def test_notify_campaign_created_disabled(self, webhook_service):
        """Test campaign notification skipped when disabled"""
        webhook_service.enabled = False
        
        result = await webhook_service.notify_campaign_created(
            webhook_urls=["https://example.com/webhook"],
            campaign_data={"city": "jaipur"}
        )
        
        assert result == []
    
    @pytest.mark.asyncio
    async def test_notify_campaign_created_no_urls(self, webhook_service):
        """Test campaign notification with no URLs"""
        webhook_service.enabled = True
        
        result = await webhook_service.notify_campaign_created(
            webhook_urls=[],
            campaign_data={"city": "jaipur"}
        )
        
        assert result == []
    
    @pytest.mark.asyncio
    @patch('backend.services.webhook_service.httpx.AsyncClient')
    async def test_notify_campaign_created_success(self, mock_client, webhook_service):
        """Test successful campaign notifications"""
        webhook_service.enabled = True
        
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
        
        result = await webhook_service.notify_campaign_created(
            webhook_urls=["https://example.com/webhook1", "https://example.com/webhook2"],
            campaign_data={"city": "jaipur", "festival": "diwali", "business_type": "jewelry"}
        )
        
        assert len(result) == 2
        assert all(result)
    
    @pytest.mark.asyncio
    async def test_notify_prediction_complete_disabled(self, webhook_service):
        """Test prediction notification skipped when disabled"""
        webhook_service.enabled = False
        
        result = await webhook_service.notify_prediction_complete(
            webhook_urls=["https://example.com/webhook"],
            prediction_data={"uplift": 2.5}
        )
        
        assert result == []
    
    def test_get_webhook_service_singleton(self):
        """Test that get_webhook_service returns singleton"""
        service1 = get_webhook_service()
        service2 = get_webhook_service()
        assert service1 is service2

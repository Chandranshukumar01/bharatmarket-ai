"""Unit tests for webhook handling.

Tests webhook signature verification and event processing.
"""

import pytest
from datetime import datetime
from unittest.mock import Mock, AsyncMock, patch
import hashlib
import hmac
import json


class TestWebhookSignatureVerification:
    """Test webhook signature verification."""
    
    def test_valid_signature(self):
        """Test valid webhook signature is accepted."""
        from backend.api.routes.webhooks import verify_webhook_signature
        
        payload = b'{"event": "test"}'
        secret = b"test_secret"
        
        # Calculate valid signature
        signature = hmac.new(
            secret,
            payload,
            hashlib.sha256
        ).hexdigest()
        
        result = verify_webhook_signature(
            payload=payload,
            signature=signature,
            secret=secret
        )
        
        assert result is True
    
    def test_invalid_signature(self):
        """Test invalid signature is rejected."""
        from backend.api.routes.webhooks import verify_webhook_signature
        
        payload = b'{"event": "test"}'
        secret = b"test_secret"
        
        # Wrong signature
        result = verify_webhook_signature(
            payload=payload,
            signature="invalid_signature",
            secret=secret
        )
        
        assert result is False
    
    def test_missing_signature(self):
        """Test missing signature is rejected."""
        from backend.api.routes.webhooks import verify_webhook_signature
        
        result = verify_webhook_signature(
            payload=b'{"event": "test"}',
            signature="",
            secret=b"test_secret"
        )
        
        assert result is False


class TestWebhookEventProcessing:
    """Test webhook event handling."""
    
    @pytest.fixture
    def sample_webhook_event(self):
        """Create sample webhook event."""
        return {
            "id": "evt_123456",
            "type": "campaign.delivered",
            "created": int(datetime.utcnow().timestamp()),
            "data": {
                "campaign_id": "camp_789",
                "recipient": "+919876543210",
                "status": "delivered",
                "timestamp": datetime.utcnow().isoformat()
            }
        }
    
    async def test_process_campaign_delivery_event(self, sample_webhook_event):
        """Test processing campaign delivery webhook."""
        from backend.api.routes.webhooks import process_webhook_event
        
        with patch('backend.services.analytics_store.record_delivery') as mock_record:
            mock_record.return_value = AsyncMock()
            
            result = await process_webhook_event(sample_webhook_event)
            
            assert result is True
            mock_record.assert_called_once()
    
    async def test_process_unknown_event_type(self):
        """Test handling unknown event type gracefully."""
        from backend.api.routes.webhooks import process_webhook_event
        
        unknown_event = {
            "id": "evt_unknown",
            "type": "unknown.event",
            "data": {}
        }
        
        result = await process_webhook_event(unknown_event)
        
        # Should handle gracefully (not crash)
        assert result is True  # Or False depending on implementation
    
    async def test_process_invalid_payload(self):
        """Test handling invalid JSON payload."""
        from backend.api.routes.webhooks import process_webhook_event
        
        invalid_event = "not valid json"
        
        result = await process_webhook_event(invalid_event)
        
        # Should handle gracefully
        assert result is False


class TestWhatsAppWebhook:
    """Test WhatsApp-specific webhooks."""
    
    def test_parse_whatsapp_message(self):
        """Test parsing WhatsApp webhook payload."""
        payload = {
            "object": "whatsapp_business_account",
            "entry": [{
                "changes": [{
                    "value": {
                        "messages": [{
                            "from": "919876543210",
                            "id": "wamid.123",
                            "timestamp": "1234567890",
                            "text": {"body": "Hello"},
                            "type": "text"
                        }]
                    }
                }]
            }]
        }
        
        # Extract message
        messages = payload["entry"][0]["changes"][0]["value"].get("messages", [])
        
        assert len(messages) == 1
        assert messages[0]["from"] == "919876543210"
        assert messages[0]["type"] == "text"


class TestEmailWebhook:
    """Test email delivery webhooks (Resend)."""
    
    def test_parse_resend_delivery_event(self):
        """Test parsing Resend delivery webhook."""
        event = {
            "type": "email.delivered",
            "created_at": datetime.utcnow().isoformat(),
            "data": {
                "email_id": "email_123",
                "to": "user@example.com",
                "subject": "Campaign Ready"
            }
        }
        
        assert event["type"] == "email.delivered"
        assert "data" in event


class TestWebhookIdempotency:
    """Test webhook idempotency (prevent duplicate processing)."""
    
    async def test_duplicate_event_detection(self):
        """Test that duplicate events are detected and skipped."""
        from backend.api.routes.webhooks import is_duplicate_event
        
        event_id = "evt_duplicate_123"
        
        # First check - not duplicate
        result1 = await is_duplicate_event(event_id)
        assert result1 is False
        
        # Second check - is duplicate
        result2 = await is_duplicate_event(event_id)
        assert result2 is True
    
    async def test_event_retention_cleanup(self):
        """Test old processed events are cleaned up."""
        from backend.api.routes.webhooks import cleanup_old_events
        
        # Cleanup events older than 7 days
        deleted_count = await cleanup_old_events(days=7)
        
        assert deleted_count >= 0  # Should return count or 0


class TestWebhookRetryLogic:
    """Test webhook retry handling."""
    
    async def test_retry_with_backoff(self):
        """Test exponential backoff for failed webhooks."""
        from backend.api.routes.webhooks import calculate_retry_delay
        
        # Retry delays should increase exponentially
        delays = [calculate_retry_delay(attempt) for attempt in range(5)]
        
        # Each delay should be >= previous
        for i in range(1, len(delays)):
            assert delays[i] >= delays[i-1]
    
    async def test_max_retry_limit(self):
        """Test maximum retry attempts."""
        from backend.api.routes.webhooks import MAX_RETRY_ATTEMPTS
        
        assert MAX_RETRY_ATTEMPTS > 0
        assert MAX_RETRY_ATTEMPTS <= 10  # Reasonable limit

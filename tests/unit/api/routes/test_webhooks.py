"""Tests for Webhooks API Routes - Industrial-grade coverage.

Based on implementation in backend.api.routes.webhooks and backend.domain.communication.webhook.
"""

import pytest
import time
import hmac
import hashlib
import json
from unittest.mock import patch, MagicMock, AsyncMock
from backend.domain.communication.webhook import WebhookService

@pytest.fixture
def mock_webhook_service():
    service = MagicMock(spec=WebhookService)
    service.enabled = True
    service.secret = "test-secret"
    service.send_webhook = AsyncMock(return_value=True)
    service.notify_campaign_created = AsyncMock(return_value=[True])
    service.notify_prediction_complete = AsyncMock(return_value=[True])
    service.verify_webhook_signature.return_value = True
    return service

@pytest.mark.unit
@pytest.mark.asyncio
class TestWebhooksAPI:
    """Tests for Webhooks API endpoints."""

    async def test_send_webhook_success(self, async_client, mock_webhook_service):
        """Test POST /api/v1/webhooks/send success path."""
        # Use dependency_overrides for robust FastAPI testing
        from backend.api.main import app
        from backend.domain.communication.webhook import get_webhook_service
        
        app.dependency_overrides[get_webhook_service] = lambda: mock_webhook_service
        
        try:
            response = await async_client.post(
                "/api/v1/webhooks/send",
                json={
                    "url": "https://example.com/webhook",
                    "event": "test.event",
                    "payload": {"data": "val"}
                }
            )
            
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert "sent successfully" in data["message"]
        finally:
            app.dependency_overrides.clear()

    async def test_get_webhook_status(self, async_client, mock_webhook_service):
        """Test GET /api/v1/webhooks/status."""
        from backend.api.main import app
        from backend.domain.communication.webhook import get_webhook_service
        
        app.dependency_overrides[get_webhook_service] = lambda: mock_webhook_service
        
        try:
            response = await async_client.get("/api/v1/webhooks/status")
            assert response.status_code == 200
            data = response.json()
            assert data["enabled"] is True
            assert data["has_secret"] is True
        finally:
            app.dependency_overrides.clear()

    async def test_notify_campaign_created(self, async_client, mock_webhook_service):
        """Test POST /api/v1/webhooks/notify/campaign-created."""
        from backend.api.main import app
        from backend.domain.communication.webhook import get_webhook_service
        
        mock_webhook_service.notify_campaign_created.return_value = [True, False]
        app.dependency_overrides[get_webhook_service] = lambda: mock_webhook_service
        
        try:
            response = await async_client.post(
                "/api/v1/webhooks/notify/campaign-created",
                json={
                    "urls": ["https://a.com", "https://b.com"],
                    "campaign_data": {"city": "Mumbai"}
                }
            )
            assert response.status_code == 200
            assert response.json()["success"] is True
            assert response.json()["results"] == [True, False]
        finally:
            app.dependency_overrides.clear()

    async def test_receive_webhook_hmac_validation(self, async_client):
        """Test POST /api/v1/webhooks/receive/{integration} HMAC validation."""
        secret = "super-secret"
        payload_str = '{"test": "data"}'
        
        expected_sig = hmac.new(
            secret.encode(),
            payload_str.encode(),
            hashlib.sha256
        ).hexdigest()
        
        from backend.core.config.settings import get_settings
        with patch("backend.api.routes.webhooks.get_settings") as mock_get_settings:
            mock_settings = MagicMock()
            mock_settings.webhook_secret = secret
            mock_settings.app_env = "development"
            mock_get_settings.return_value = mock_settings
            
            # Valid signature
            response = await async_client.post(
                "/api/v1/webhooks/receive/zapier",
                content=payload_str,
                headers={
                    "x-webhook-signature": expected_sig,
                    "x-webhook-timestamp": str(int(time.time())),
                    "x-webhook-id": "unique-123"
                }
            )
            assert response.status_code == 200
            
            # Invalid signature
            response = await async_client.post(
                "/api/v1/webhooks/receive/zapier",
                content=payload_str,
                headers={
                    "x-webhook-signature": "bogus",
                    "x-webhook-timestamp": str(int(time.time())),
                    "x-webhook-id": "unique-456"
                }
            )
            assert response.status_code == 401

@pytest.mark.unit
class TestWebhookLogic:
    """Tests for internal webhook logic functions."""

    def test_replay_protection(self):
        """Test replay attack prevention logic."""
        from backend.api.routes.webhooks import _check_and_store_replay_key, _webhook_replay_cache
        
        _webhook_replay_cache.clear()
        key = "replay-123"
        
        assert _check_and_store_replay_key(key) is False
        assert _check_and_store_replay_key(key) is True
        
        _webhook_replay_cache[key] = time.time() - 1 
        assert _check_and_store_replay_key(key) is False

    def test_signature_generation(self):
        """Test signature generation in WebhookService."""
        service = WebhookService()
        service.secret = "secret"
        payload = "test"
        sig = service._generate_signature(payload)
        expected = hmac.new(b"secret", b"test", hashlib.sha256).hexdigest()
        assert sig == expected

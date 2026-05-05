"""
Unit Tests: Webhook Service - External System Reliability

CRITICAL DOMAIN: Webhooks (External System Failures)
Converted to stateful behavior tests via FakeHttpClient (Phase 6).

BEHAVIORS COVERED:
- webhooks/delivery
- webhooks/retry
- webhooks/circuit_breaker
- webhooks/signature_validation
"""

import pytest
from unittest.mock import patch
from uuid import uuid4
import hmac
import hashlib
from apps.backend.services.webhook_service import WebhookService

pytestmark = pytest.mark.unit

# ============================================================================
# FAKE SURROGATES
# ============================================================================

class FakeHttpResponse:
    def __init__(self, status_code: int, text: str):
        self.status_code = status_code
        self.text = text

class FakeHttpClient:
    """In-memory deterministic HTTP client simulating network outcomes."""
    def __init__(self):
        self.post_responses = {}
        self.requests_log = []
    
    def set_response_sequence(self, url: str, responses: list):
        self.post_responses[url] = responses
        
    async def post(self, url: str, **kwargs):
        self.requests_log.append({"url": url, "kwargs": kwargs})
        responses = self.post_responses.get(url, [FakeHttpResponse(200, "OK")])
        if not responses:
            return FakeHttpResponse(200, "OK")
        # Pop the next response in sequence, or keep returning the last one
        resp = responses.pop(0) if len(responses) > 1 else responses[0]
        return resp

class FakeDbSession:
    """In-memory DB session for webhook state."""
    pass

@pytest.fixture
def fake_http():
    return FakeHttpClient()

@pytest.fixture
def fake_db():
    return FakeDbSession()

@pytest.fixture
def webhook_payload():
    return {
        "event": "campaign.created",
        "data": {"campaign_id": "test-id", "status": "active"},
        "timestamp": "2026-04-22T10:00:00Z"
    }

# ==========================================================================
# WEBHOOK DELIVERY TESTS
# ==========================================================================

@pytest.mark.asyncio
async def test_deliver_webhook_success(fake_http, fake_db, webhook_payload):
    """
    BEHAVIOR_ID: INT_070
    BEHAVIOR: Successfully deliver webhook to subscriber and assert network payload state.
    """
    webhook_url = "https://example.com/webhook"
    fake_http.set_response_sequence(webhook_url, [FakeHttpResponse(200, "OK")])
    
    service = WebhookService(fake_db, enabled=True)
    with patch.object(service, '_get_http_client', return_value=fake_http):
        result = await service.deliver_webhook(webhook_url, webhook_payload)
        
        # Outcome Assertions
        assert result is True
        assert len(fake_http.requests_log) == 1
        assert fake_http.requests_log[0]["url"] == webhook_url
        assert "json" in fake_http.requests_log[0]["kwargs"]
        assert fake_http.requests_log[0]["kwargs"]["json"] == webhook_payload

@pytest.mark.asyncio
async def test_deliver_webhook_4xx_failure(fake_http, fake_db, webhook_payload):
    """
    BEHAVIOR_ID: INT_071
    BEHAVIOR: Handle 4xx errors as permanent failure without looping.
    """
    webhook_url = "https://example.com/webhook"
    fake_http.set_response_sequence(webhook_url, [FakeHttpResponse(404, "Not Found")])
    
    service = WebhookService(fake_db, enabled=True)
    with patch.object(service, '_get_http_client', return_value=fake_http):
        result = await service.deliver_webhook(webhook_url, webhook_payload)
        
        # Outcome Assertions
        assert result is False  # Permanent failure
        assert len(fake_http.requests_log) == 1  # No retries for 4xx

@pytest.mark.asyncio
async def test_deliver_webhook_5xx_retry(fake_http, fake_db, webhook_payload):
    """
    BEHAVIOR_ID: INT_072
    BEHAVIOR: Retry on 5xx server errors and succeed.
    """
    webhook_url = "https://example.com/webhook"
    fake_http.set_response_sequence(webhook_url, [
        FakeHttpResponse(503, "Service Unavailable"),
        FakeHttpResponse(200, "OK")
    ])
    
    service = WebhookService(fake_db, enabled=True)
    with patch.object(service, '_get_http_client', return_value=fake_http):
        result = await service.deliver_webhook(webhook_url, webhook_payload)
        
        # Outcome Assertions
        assert result is True
        assert len(fake_http.requests_log) == 2  # State assertion of retry logic
        assert fake_http.requests_log[0]["url"] == webhook_url
        assert fake_http.requests_log[1]["url"] == webhook_url

# ==========================================================================
# WEBHOOK SIGNATURE VALIDATION TESTS
# ==========================================================================

@pytest.mark.asyncio
async def test_validate_webhook_signature_success(fake_db):
    """
    BEHAVIOR_ID: INT_073
    BEHAVIOR: Validate webhook signature with correct secret.
    """
    payload = '{"event":"test","data":{}}'
    secret = "webhook_secret_123"
    signature = hmac.new(
        secret.encode(),
        payload.encode(),
        hashlib.sha256
    ).hexdigest()
    
    service = WebhookService(fake_db)
    result = await service.validate_webhook_signature(payload, signature, secret)
    assert result is True

@pytest.mark.asyncio
async def test_validate_webhook_signature_invalid(fake_db):
    """
    BEHAVIOR_ID: INT_074
    BEHAVIOR: Reject webhook with invalid signature.
    """
    payload = '{"event":"test","data":{}}'
    secret = "webhook_secret_123"
    invalid_signature = "invalid_signature"
    
    service = WebhookService(fake_db)
    result = await service.validate_webhook_signature(payload, invalid_signature, secret)
    assert result is False

# ==========================================================================
# CIRCUIT BREAKER TESTS
# ==========================================================================

@pytest.mark.asyncio
async def test_circuit_breaker_state_transitions(fake_db):
    """
    BEHAVIOR_ID: INT_075_076
    BEHAVIOR: Circuit breaker transitions from closed to open, then half-open after timeout.
    """
    webhook_url = "https://unreliable.com/webhook"
    service = WebhookService(fake_db)
    
    # 1. State: Closed
    assert await service.is_circuit_open(webhook_url) is False
    
    # Simulate failures
    for _ in range(5):
        service.record_failure(webhook_url)
        
    # 2. State: Open
    assert await service.is_circuit_open(webhook_url) is True
    
    # 3. State: Half-Open (Mock time progression)
    from datetime import datetime, timedelta, UTC
    future_time = datetime.now(UTC) + timedelta(seconds=120)
    
    with patch('apps.backend.services.webhook_service.datetime') as mock_datetime:
        mock_datetime.now.return_value = future_time
        assert await service.is_circuit_open(webhook_url) is False

# ==========================================================================
# WEBHOOK BATCHING TESTS
# ==========================================================================

@pytest.mark.asyncio
async def test_batch_webhooks_success(fake_http, fake_db):
    """
    BEHAVIOR_ID: INT_077
    BEHAVIOR: Batch multiple webhooks for efficiency.
    """
    webhooks = [
        {"url": "https://a.com/webhook", "payload": {"event": "a"}},
        {"url": "https://b.com/webhook", "payload": {"event": "b"}},
    ]
    
    fake_http.set_response_sequence("https://a.com/webhook", [FakeHttpResponse(200, "OK")])
    fake_http.set_response_sequence("https://b.com/webhook", [FakeHttpResponse(200, "OK")])
    
    service = WebhookService(fake_db, enabled=True)
    
    with patch.object(service, '_validate_webhook_url', return_value=None):
        with patch.object(service, '_get_http_client', return_value=fake_http):
            results = await service.batch_deliver_webhooks(webhooks)
            
            # Outcome Assertions
            assert len(results) == 2
            assert all(results)
            assert len(fake_http.requests_log) == 2
            urls_hit = [req["url"] for req in fake_http.requests_log]
            assert "https://a.com/webhook" in urls_hit
            assert "https://b.com/webhook" in urls_hit

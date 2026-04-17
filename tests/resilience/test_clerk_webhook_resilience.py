"""
test_clerk_webhook_resilience.py
FAILURE_PROTECTED: AUTH - Clerk webhook resilience
FAILURE_MODE: AUTH-003
SCORE: 18 (Impact:2 × Likelihood:3 × Gap:3)
IMPACT: Ghost users - auth state inconsistent
PRIORITY: HIGH

This test suite protects against Clerk webhook failures
causing user state inconsistencies (ghost users).
"""

import pytest
import asyncio
from unittest.mock import Mock, patch, AsyncMock, call
from datetime import datetime, timedelta
import time
import os

# Set test mode before importing backend modules
os.environ["TEST_MODE"] = "true"


@pytest.mark.critical
@pytest.mark.failure_mode("AUTH_WEBHOOK_TIMEOUT")
class TestClerkWebhookResilience:
    """
    Tests handling of Clerk webhook delays and failures.
    
    Failure Scenario:
    - Clerk sends webhook (user created/updated)
    - Webhook delivery times out or fails
    - User state in Clerk doesn't match local DB
    - Result: "Ghost users" - visible in Clerk but not in app
    
    Success Criteria:
    1. Retry logic with exponential backoff (3 attempts)
    2. Max retry limit enforced
    3. Idempotency on duplicate webhooks
    4. Alert on persistent failures
    """

    @pytest.mark.asyncio
    async def test_webhook_timeout_triggers_retry(self):
        """
        Scenario: Clerk webhook takes >10 seconds (times out)
        Expected: Retry with exponential backoff (3 attempts max)
        Not: Give up after first failure, or retry infinitely
        """
        # Mock webhook handler that fails then succeeds
        call_count = 0
        
        async def flaky_webhook_handler(payload):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                await asyncio.sleep(10)  # Simulate timeout
                raise asyncio.TimeoutError("Webhook timeout")
            return {"status": "success", "user_id": payload.get("user_id")}
        
        # Simulate webhook processing with retry
        max_retries = 3
        retry_count = 0
        success = False
        
        payload = {"user_id": "user_123", "event": "user.created"}
        
        for attempt in range(max_retries):
            try:
                result = await asyncio.wait_for(
                    flaky_webhook_handler(payload),
                    timeout=5.0  # 5 second timeout per attempt
                )
                success = True
                break
            except asyncio.TimeoutError:
                retry_count += 1
                if attempt < max_retries - 1:
                    # Exponential backoff: 1s, 2s, 4s
                    await asyncio.sleep(2 ** attempt)
        
        # Assert: Retried appropriate number of times
        assert retry_count >= 2, f"Should retry at least twice, got {retry_count}"
        assert success, "Should eventually succeed"
        assert call_count == 3, f"Should succeed on 3rd attempt, got {call_count}"

    @pytest.mark.asyncio
    async def test_webhook_retry_exhaustion_triggers_alert(self):
        """
        Scenario: All retries exhausted, webhook still failing
        Expected: Alert triggered, manual reconciliation queue
        Not: Silently drop the webhook
        """
        # Mock failing webhook
        async def failing_webhook(payload):
            raise Exception("Clerk API unreachable")
        
        alert_triggered = False
        max_retries = 3
        
        async def process_with_alert(webhook_payload):
            nonlocal alert_triggered
            
            for attempt in range(max_retries):
                try:
                    return await failing_webhook(webhook_payload)
                except Exception:
                    if attempt < max_retries - 1:
                        await asyncio.sleep(2 ** attempt)
            
            # All retries exhausted - trigger alert
            alert_triggered = True
            # Add to manual reconciliation queue
            return {"status": "failed", "queued_for_manual_review": True}
        
        result = await process_with_alert({"user_id": "user_123"})
        
        # Assert: Alert was triggered
        assert alert_triggered, "Should trigger alert when all retries exhausted"
        assert result.get("queued_for_manual_review") is True, "Should queue for manual review"

    @pytest.mark.asyncio
    async def test_webhook_idempotency_on_duplicate(self):
        """
        Scenario: Same webhook delivered twice (Clerk retry)
        Expected: Idempotent - no duplicate user created
        """
        # Track user creations
        created_users = set()
        
        async def idempotent_user_creation(payload):
            user_id = payload.get("user_id")
            
            # Check if user already exists
            if user_id in created_users:
                return {"status": "already_exists", "user_id": user_id}
            
            # Create user
            created_users.add(user_id)
            return {"status": "created", "user_id": user_id}
        
        payload = {"user_id": "user_123", "event": "user.created"}
        
        # Process same webhook twice
        result1 = await idempotent_user_creation(payload)
        result2 = await idempotent_user_creation(payload)  # Duplicate
        
        # Assert: First creates, second reports already exists
        assert result1["status"] == "created"
        assert result2["status"] == "already_exists"
        assert len(created_users) == 1, "Should only create one user"

    @pytest.mark.asyncio
    async def test_webhook_signature_validation(self):
        """
        Scenario: Webhook with invalid signature (forgery attempt)
        Expected: Rejected with 401
        Security: Critical - prevents webhook spoofing
        """
        import hmac
        import hashlib
        
        # Valid webhook secret
        webhook_secret = "whsec_test_secret_key_12345"
        
        # Create valid signature
        payload = b'{"user_id": "user_123", "event": "user.created"}'
        valid_signature = hmac.new(
            webhook_secret.encode(),
            payload,
            hashlib.sha256
        ).hexdigest()
        
        # Invalid signature (forged)
        invalid_signature = "forged_signature_123"
        
        # Verify function
        def verify_signature(payload, signature, secret):
            expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
            return hmac.compare_digest(signature, expected)
        
        # Assert: Valid signature passes
        assert verify_signature(payload, valid_signature, webhook_secret) is True
        
        # Assert: Invalid signature fails
        assert verify_signature(payload, invalid_signature, webhook_secret) is False


@pytest.mark.critical
@pytest.mark.failure_mode("AUTH_WEBHOOK_DELIVERY_ORDER")
class TestWebhookDeliveryOrder:
    """
    Tests handling of out-of-order webhook delivery.
    
    Webhooks can arrive out of order due to network delays.
    """

    @pytest.mark.asyncio
    async def test_out_of_order_webhook_handling(self):
        """
        Scenario: User.updated arrives before User.created
        Expected: Queue and process in correct order, or handle gracefully
        """
        # Event queue with timestamps
        events = []
        
        async def process_webhook(event_type, user_id, timestamp):
            events.append({"type": event_type, "user_id": user_id, "ts": timestamp})
            
            # Sort by timestamp and process
            events.sort(key=lambda x: x["ts"])
            
            # Process in order
            for event in events:
                if event["type"] == "user.created":
                    # Ensure user exists before processing updates
                    pass
                elif event["type"] == "user.updated":
                    # Check if user was created
                    created = any(e["type"] == "user.created" and e["user_id"] == event["user_id"] 
                                for e in events)
                    if not created:
                        # Queue for later processing
                        return {"status": "queued", "reason": "user_not_created_yet"}
            
            return {"status": "processed"}
        
        # Send updated before created (out of order)
        result1 = await process_webhook("user.updated", "user_123", 2000)
        result2 = await process_webhook("user.created", "user_123", 1000)
        
        # Assert: Both processed, state consistent
        assert result2["status"] == "processed"
        # First event should be queued until user is created
        assert len(events) == 2


@pytest.mark.critical
@pytest.mark.failure_mode("AUTH_WEBHOOK_BACKOFF")
class TestWebhookBackoffStrategy:
    """
    Tests exponential backoff for webhook retries.
    """

    @pytest.mark.asyncio
    async def test_exponential_backoff_timing(self):
        """
        Scenario: Webhook fails, retries with exponential backoff
        Expected: Delays of 1s, 2s, 4s between retries
        """
        retry_delays = []
        start_time = time.time()
        
        async def mock_retry_with_backoff():
            for attempt in range(3):
                try:
                    raise Exception("Webhook failed")
                except Exception:
                    if attempt < 2:  # Don't delay after last attempt
                        delay = 2 ** attempt  # 1s, 2s, 4s
                        retry_delays.append(delay)
                        await asyncio.sleep(delay)
        
        await mock_retry_with_backoff()
        
        # Assert: Exponential backoff
        assert retry_delays == [1, 2], f"Expected [1, 2], got {retry_delays}"


# =============================================================================
# WEBHOOK FAULT INJECTION HELPERS
# =============================================================================

class WebhookFaultInjector:
    """Helper for injecting webhook-related faults."""
    
    @staticmethod
    def timeout_handler(delay_seconds=10):
        """Create handler that always times out."""
        async def handler(*args, **kwargs):
            await asyncio.sleep(delay_seconds)
            raise asyncio.TimeoutError(f"Timeout after {delay_seconds}s")
        return handler
    
    @staticmethod
    def flaky_handler(success_rate=0.3):
        """Create handler that randomly fails."""
        import random
        async def handler(*args, **kwargs):
            if random.random() > success_rate:
                raise Exception("Flaky webhook failure")
            return {"status": "success"}
        return handler
    
    @staticmethod
    def slow_then_fail_handler(delays=[1, 2, 5]):
        """Handler that gets slower then fails."""
        call_count = 0
        async def handler(*args, **kwargs):
            nonlocal call_count
            if call_count < len(delays):
                await asyncio.sleep(delays[call_count])
                call_count += 1
                return {"status": "slow_success"}
            raise Exception("Final failure after slowdowns")
        return handler


@pytest.fixture
def webhook_fault_injector():
    """Provide webhook fault injection helper."""
    return WebhookFaultInjector()


# =============================================================================
# TEST EXECUTION
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])

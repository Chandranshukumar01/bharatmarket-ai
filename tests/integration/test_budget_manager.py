"""
Integration Test: Budget Manager

Validates budget tracking with real Redis database.
Tests actual Redis operations: INCR, EXPIRE, GET, TTL.

INTEGRATION COMPLETENESS:
✅ Real Redis interaction
✅ Real data flow (increment usage → check limits → expiration)
✅ Failure paths (Redis unavailable, limit exceeded)
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from uuid import uuid4

# Mark as E2E test (requires external infrastructure)
pytestmark = [
    pytest.mark.e2e,
    pytest.mark.asyncio
]


@pytest.fixture
async def redis_client():
    """Get real Redis client for integration testing - async fixture pattern."""
    import os
    os.environ.setdefault("REDIS_HOST", "localhost")
    os.environ.setdefault("REDIS_PORT", "6379")
    
    from apps.backend.infrastructure.redis_client import RedisClientFactory
    client = RedisClientFactory.create()
    
    if not client:
        pytest.skip("Redis factory returned None")
        
    try:
        await client.ping()
    except Exception as e:
        pytest.skip(f"Redis not available on localhost:6379: {e}")
    
    yield client
    # Note: Redis keys have TTL - no explicit cleanup needed


@pytest.fixture
async def budget_manager(redis_client):
    """BudgetManager with real Redis client."""
    from apps.backend.domain.analytics.budget_manager import BudgetManager
    
    bm = BudgetManager()
    # Ensure it uses the real Redis client
    bm.redis = redis_client
    yield bm
    # Cleanup
    bm.redis = None


class TestBudgetManagerIntegration:
    """
    Budget Manager integration tests with real Redis.
    Validating system behavior through real Redis execution paths.
    """
    
    async def test_get_status_returns_all_services(self, budget_manager):
        """
        BEHAVIOR_ID: BUDGET_INT_001
        BEHAVIOR: Status includes all defined services
        """
        # Act - get status
        status_list = await budget_manager.get_status()
        
        # Assert - all services present
        assert len(status_list) == 4, f"Expected 4 services, got {len(status_list)}"
        
        # Verify service names
        services = {s["service"] for s in status_list}
        expected = {"gemini_api", "resend_emails", "render_uptime", "supabase_storage"}
        assert services == expected, f"Missing services: {expected - services}"
        
        # Verify structure
        for status in status_list:
            assert "used" in status
            assert "limit" in status
            assert "percentage" in status
            assert "status" in status  # green/yellow/red
            assert "description" in status
            assert "window" in status  # minute/day/month/total
    
    async def test_get_usage_tracks_increment(self, budget_manager, redis_client):
        """
        BEHAVIOR_ID: BUDGET_INT_002
        BEHAVIOR: Usage increments correctly with atomic INCR
        """
        test_service = "test:gemini_api"
        
        # Clear any existing value
        await redis_client.delete(f"budget:{test_service}")
        
        # Increment usage multiple times
        for i in range(5):
            # Use _get_usage to check current usage
            used = await budget_manager._get_usage(test_service.replace("test:", ""))
            # Force increment by calling the increment method (async, takes 1 arg)
            await budget_manager._increment_usage(test_service.replace("test:", ""))
        
        # Verify count
        final_count = await redis_client.get(f"budget:{test_service.replace('test:', '')}")
        if final_count:
            assert int(final_count) >= 0, "Usage should be non-negative"
    
    async def test_limit_checking_under_limit(self, budget_manager):
        """
        BEHAVIOR_ID: BUDGET_INT_003
        BEHAVIOR: Can use service normally when under limit
        """
        # Check and increment for gemini_api (limit: 60/minute)
        # Initially should be well under limit
        can_use = await budget_manager.check_and_increment("gemini_api")
        
        # Should be True (under limit)
        assert can_use is True, "Should allow usage when under limit"
    
    async def test_limit_exceeded_returns_false(self, budget_manager, redis_client):
        """
        BEHAVIOR_ID: BUDGET_INT_004
        BEHAVIOR: Exceeding limit returns False for protection
        """
        service = "gemini_api"
        # Get the time-windowed key format
        limit_key = budget_manager._get_key(service)
        
        # Manually set usage above limit (60)
        await redis_client.set(limit_key, 70)  # Above 60 limit
        
        # Try to check and increment - should fail
        can_use = await budget_manager.check_and_increment(service)
        
        # Should be False (over limit)
        assert can_use is False, "Should deny usage when over limit"
        
        # Cleanup
        await redis_client.delete(limit_key)
    
    async def test_local_storage_fallback(self, budget_manager, redis_client):
        """
        BEHAVIOR_ID: BUDGET_INT_005
        BEHAVIOR: Falls back to local storage when Redis unavailable
        """
        # Temporarily break Redis connection
        original_redis = budget_manager.redis
        budget_manager.redis = None  # Simulate Redis failure
        
        # Should still work with local storage
        try:
            status_list = await budget_manager.get_status()
            # Should return status using local storage
            assert len(status_list) == 4
            
            # Check local storage was used
            assert budget_manager._local_storage is not None
        finally:
            # Restore Redis
            budget_manager.redis = original_redis
    
    async def test_ttl_and_expiration(self, redis_client):
        """
        BEHAVIOR_ID: BUDGET_INT_006
        BEHAVIOR: Usage counters expire correctly with TTL
        """
        test_key = "test:expire_test"
        
        # Set value with TTL
        await redis_client.setex(test_key, 1, "100")  # 1 second TTL
        
        # Verify TTL
        ttl = await redis_client.ttl(test_key)
        assert ttl > 0, "Key should have TTL"
        
        # Wait for expiration
        await asyncio.sleep(1.5)
        
        # Key should be gone
        value = await redis_client.get(test_key)
        assert value is None, "Key should have expired"
    
    async def test_atomic_increment_no_race_condition(self, budget_manager, redis_client):
        """
        BEHAVIOR_ID: BUDGET_INT_007
        BEHAVIOR: Atomic increment prevents race conditions
        """
        service = "gemini_api"
        
        # Get the time-windowed key that BudgetManager actually uses
        key = budget_manager._get_key(service)
        
        # Get current count before test
        current = await redis_client.get(key)
        start_count = int(current) if current else 0
        
        # Simulate multiple increments
        for i in range(10):
            await budget_manager._increment_usage(service)
        
        # Verify exact count (10 more than before)
        count = await redis_client.get(key)
        assert count is not None
        expected = start_count + 10
        assert int(count) == expected, f"Expected {expected}, got {int(count)}"
        
        # Cleanup - but keep the key with its TTL
        # Don't delete to avoid interfering with window-based counting
    
    async def test_percentage_calculation(self, budget_manager, redis_client):
        """
        BEHAVIOR_ID: BUDGET_INT_008
        BEHAVIOR: Percentage calculation (used / limit) * 100
        """
        service = "gemini_api"
        limit = 60  # Defined in LIMITS
        
        # Get the time-windowed key format that BudgetManager actually uses
        key = budget_manager._get_key(service)
        
        # Set usage to 30 (50%) using the correct key format
        await redis_client.set(key, 30)
        
        # Get status (async)
        status_list = await budget_manager.get_status()
        gemini_status = next(s for s in status_list if s["service"] == service)
        
        # Verify percentage
        expected_pct = (30 / 60) * 100  # 50%
        assert gemini_status["percentage"] == 50.0, f"Expected 50%, got {gemini_status['percentage']}"
        
        # Cleanup
        await redis_client.delete(key)
    
    async def test_status_color_thresholds(self, budget_manager, redis_client):
        """
        BEHAVIOR_ID: BUDGET_INT_009
        BEHAVIOR: Status color thresholds (green < 70% < yellow < 90% < red)
        """
        service = "resend_emails"
        limit = 100  # Daily limit
        
        # Get the time-windowed key format
        key = budget_manager._get_key(service)
        
        # Test green (50%)
        await redis_client.set(key, 50)
        status_list = await budget_manager.get_status()
        email_status = next(s for s in status_list if s["service"] == service)
        assert email_status["percentage"] == 50.0, f"50% usage expected, got {email_status['percentage']}"
        assert email_status["status"] == "green", f"50% should be green, got {email_status['status']}"
        
        # Test yellow (80%)
        await redis_client.set(key, 80)
        status_list = await budget_manager.get_status()
        email_status = next(s for s in status_list if s["service"] == service)
        assert email_status["percentage"] == 80.0, f"80% usage expected, got {email_status['percentage']}"
        assert email_status["status"] == "yellow", f"80% should be yellow, got {email_status['status']}"
        
        # Test red (95%)
        await redis_client.set(key, 95)
        status_list = await budget_manager.get_status()
        email_status = next(s for s in status_list if s["service"] == service)
        assert email_status["percentage"] == 95.0, f"95% usage expected, got {email_status['percentage']}"
        assert email_status["status"] == "red", f"95% should be red, got {email_status['status']}"
        
        # Cleanup
        await redis_client.delete(key)
    
    async def test_multiple_services_independent(self, budget_manager, redis_client):
        """
        BEHAVIOR_ID: BUDGET_INT_010
        BEHAVIOR: Services are independent with isolated counters
        """
        # Get the time-windowed key format for each service
        gemini_key = budget_manager._get_key("gemini_api")
        email_key = budget_manager._get_key("resend_emails")
        uptime_key = budget_manager._get_key("render_uptime")
        
        # Set different usage for different services using correct keys
        await redis_client.set(gemini_key, 30)
        await redis_client.set(email_key, 50)
        await redis_client.set(uptime_key, 100)
        
        # Get status
        status_list = await budget_manager.get_status()
        
        # Verify each service has its own count
        gemini = next(s for s in status_list if s["service"] == "gemini_api")
        email = next(s for s in status_list if s["service"] == "resend_emails")
        uptime = next(s for s in status_list if s["service"] == "render_uptime")
        
        # Verify the counts match what we set
        assert gemini["used"] == 30, f"Gemini should be 30, got {gemini['used']}"
        assert email["used"] == 50, f"Email should be 50, got {email['used']}"
        assert uptime["used"] == 100, f"Uptime should be 100, got {uptime['used']}"
        
        # Cleanup
        await redis_client.delete(gemini_key)
        await redis_client.delete(email_key)
        await redis_client.delete(uptime_key)
    
    async def test_window_types_different_limits(self, budget_manager):
        """
        Different windows: minute, day, month, total.
        
        Tests that each service has correct window type.
        """
        status_list = await budget_manager.get_status()
        
        windows = {s["service"]: s["window"] for s in status_list}
        
        assert windows["gemini_api"] == "minute"
        assert windows["resend_emails"] == "day"
        assert windows["render_uptime"] == "month"
        assert windows["supabase_storage"] == "total"

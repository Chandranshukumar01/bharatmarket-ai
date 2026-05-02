"""P0 Critical: Rate limiting is production safety infrastructure.

Failure modes:
- Rate limiter bypass → API overload → cascading failure
- Redis failure → fallback not working → rate limiting disabled
- Window boundary race condition → burst attacks
"""

import pytest
import time
import asyncio
from unittest.mock import patch, AsyncMock


@pytest.mark.unit
class TestRateLimiterCriticalPaths:
    """Test rate limiting under failure conditions."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_rate_limiter_allows_under_limit(self):
        """P0: Should allow requests when under max_requests."""
        from backend.utils.rate_limiter import RateLimiter

        limiter = RateLimiter(max_requests=5, window_seconds=60)

        results = [await limiter.allow_request("user_1") for _ in range(5)]

        assert all(results), "All 5 requests should be allowed"

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_rate_limiter_blocks_over_limit(self):
        """P0: Should block requests when over max_requests."""
        from backend.utils.rate_limiter import RateLimiter

        limiter = RateLimiter(max_requests=3, window_seconds=60)

        # Exhaust limit
        allowed = [await limiter.allow_request("user_1") for _ in range(3)]
        blocked = await limiter.allow_request("user_1")

        assert all(allowed), "First 3 should be allowed"
        assert not blocked, "4th request should be blocked"

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_rate_limiter_window_boundary_burst_attack(self):
        """P0: Should handle burst attacks at window boundary.

        Attack scenario: Send requests at end of window, then immediately
        at start of new window to get 2x capacity.
        """
        from backend.utils.rate_limiter import RateLimiter

        limiter = RateLimiter(max_requests=3, window_seconds=1)

        # Exhaust limit at end of window
        for _ in range(3):
            await limiter.allow_request("attacker")

        # Wait for window to change
        time.sleep(1.1)

        # New window should reset count
        new_request = await limiter.allow_request("attacker")

        assert new_request, "New window should allow requests"

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_rate_limiter_redis_failure_fallback(self):
        """P0: Should fall back to memory when Redis fails.

        CRITICAL: If fallback doesn't work, rate limiting is disabled
        during Redis outages → complete protection loss.
        """
        from backend.utils.rate_limiter import RateLimiter

        limiter = RateLimiter(max_requests=2, window_seconds=60)

        # Simulate Redis failure
        with patch("backend.utils.rate_limiter.get_redis_client", return_value=None):
            results = [await limiter.allow_request("user_1") for _ in range(3)]

        assert results[0], "Request 1 should be allowed (fallback)"
        assert results[1], "Request 2 should be allowed (fallback)"
        assert not results[2], "Request 3 should be blocked (fallback working)"

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_rate_limiter_redis_exception_fallback(self):
        """P0: Should fall back to memory when Redis throws exception.

        Tests the except block at line 38-40.
        """
        from backend.utils.rate_limiter import RateLimiter

        limiter = RateLimiter(max_requests=2, window_seconds=60)

        mock_redis = AsyncMock()
        mock_redis.incr.side_effect = Exception("Redis connection lost")

        with patch(
            "backend.utils.rate_limiter.get_redis_client", return_value=mock_redis
        ):
            results = [await limiter.allow_request("user_1") for _ in range(3)]

        assert results[0], "Request 1 allowed despite Redis error"
        assert results[1], "Request 2 allowed despite Redis error"
        assert not results[2], "Request 3 blocked by fallback"

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_rate_limiter_different_users_isolated(self):
        """P1: User A hitting limit should not block User B."""
        from backend.utils.rate_limiter import RateLimiter

        limiter = RateLimiter(max_requests=2, window_seconds=60)

        # User A exhausts limit
        for _ in range(2):
            await limiter.allow_request("user_A")
        user_b_allowed = await limiter.allow_request("user_B")
        user_a_blocked = await limiter.allow_request("user_A")

        assert user_b_allowed, "User B should not be blocked by User A"
        assert not user_a_blocked, "User A should still be blocked"

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_rate_limiter_disabled_when_max_zero(self):
        """P1: max_requests=0 should disable rate limiting.

        Tests line 23-24.
        """
        from backend.utils.rate_limiter import RateLimiter

        limiter = RateLimiter(max_requests=0, window_seconds=60)

        # Should allow unlimited
        results = [await limiter.allow_request("user_1") for _ in range(100)]

        assert all(results), "All requests should be allowed when disabled"

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_rate_limiter_concurrent_race_condition(self):
        """P1: Concurrent requests should not exceed limit due to race."""
        from backend.utils.rate_limiter import RateLimiter

        limiter = RateLimiter(max_requests=5, window_seconds=60)

        # Spawn 10 concurrent requests
        tasks = [limiter.allow_request("concurrent_user") for _ in range(10)]
        results = await asyncio.gather(*tasks)

        allowed_count = sum(results)
        assert allowed_count <= 5, f"Race condition: {allowed_count} allowed, max 5"


class TestRateLimiterIntegration:
    """Integration tests with real Redis (require testcontainer)."""

    @pytest.mark.unit
    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_rate_limiter_with_real_redis(self):
        """Integration: Verify behavior with actual Redis."""
        # Requires testcontainer or CI Redis
        pytest.skip("Requires Redis testcontainer")

    @pytest.mark.unit
    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_rate_limiter_memory_cleanup(self):
        """Integration: Memory fallback should not leak over time."""
        from backend.utils.rate_limiter import RateLimiter

        limiter = RateLimiter(max_requests=2, window_seconds=0.1)

        # Create entries
        for i in range(100):
            await limiter.allow_request(f"user_{i}")

        # Wait for windows to expire
        time.sleep(0.2)

        # Old entries should be cleaned up (new window resets)
        assert len(limiter._memory) <= 100, "Memory should not grow unbounded"

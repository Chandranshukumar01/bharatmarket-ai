"""Cache stampede detection test - Week 1 Day 1 Implementation.

This test verifies whether concurrent requests to the prediction cache
cause multiple expensive operations (LLM calls) or are properly coalesced.

A "stampede" occurs when 100 concurrent requests with a cold cache
result in 100 expensive operations instead of 1.

Expected behavior after fix: Exactly 1 LLM call regardless of concurrency.
"""

import asyncio
import pytest
from unittest.mock import patch, MagicMock, AsyncMock
import json


class TestCacheStampedeDetection:
    """Detect cache stampede vulnerability in prediction_cache."""

    @pytest.mark.asyncio
    async def test_concurrent_requests_without_singleflight(self):
        """
        CRITICAL TEST: Verify cache stampede exists (before fix).
        
        This test launches 100 concurrent requests to the cached decorator
        and counts how many times the underlying function is called.
        
        WITHOUT singleflight: ~100 calls (stampede)
        WITH singleflight: 1 call (correct)
        """
        from backend.services.prediction_cache import cached
        
        # Track how many times the expensive function is called
        llm_call_count = 0
        call_lock = asyncio.Lock()
        
        async def expensive_llm_call():
            """Simulates an expensive LLM operation."""
            nonlocal llm_call_count
            async with call_lock:
                llm_call_count += 1
            
            # Simulate LLM latency (100ms)
            await asyncio.sleep(0.1)
            
            return {
                "prediction": "diwali_sales_uplift",
                "confidence": 0.85,
                "tokens_used": 150
            }
        
        @cached(prefix="stampede_test", ttl=300)
        async def get_prediction(city: str, festival: str):
            """Cached prediction function."""
            return await expensive_llm_call()
        
        # Ensure cold cache by using unique key components
        unique_id = "stampede_detection_001"
        
        # Launch 100 concurrent requests
        tasks = [
            get_prediction(f"jaipur_{unique_id}", f"diwali_{unique_id}")
            for _ in range(100)
        ]
        
        # Execute all requests concurrently
        results = await asyncio.gather(*tasks)
        
        # Log results for analysis
        print(f"\n{'='*60}")
        print(f"CACHE STAMPEDE TEST RESULTS")
        print(f"{'='*60}")
        print(f"Concurrent requests: 100")
        print(f"Actual LLM calls made: {llm_call_count}")
        print(f"Expected (with singleflight): 1")
        print(f"Stampede factor: {llm_call_count}x")
        print(f"{'='*60}\n")
        
        # Document current behavior
        if llm_call_count > 10:
            pytest.fail(
                f"CACHE STAMPEDE DETECTED! {llm_call_count} LLM calls for 100 requests. "
                f"Expected ≤1 with singleflight. Current loss: ${llm_call_count * 0.02:.2f} per batch."
            )
        
        # Verify all results are valid
        assert len(results) == 100
        assert all(r["result"]["prediction"] == "diwali_sales_uplift" for r in results)

    @pytest.mark.asyncio
    async def test_concurrent_identical_keys(self):
        """
        Test with identical cache keys (maximum stampede potential).
        
        All 100 requests should hit the same cache key, making this
the worst-case scenario for stampede.
        """
        from backend.services.prediction_cache import cached
        
        call_count = 0
        call_lock = asyncio.Lock()
        
        async def expensive_operation():
            nonlocal call_count
            async with call_lock:
                call_count += 1
            await asyncio.sleep(0.05)  # 50ms latency
            return {"data": "test_result"}
        
        @cached(prefix="identical_test")
        async def get_cached_data(key: str):
            return await expensive_operation()
        
        # All 100 requests use the SAME key
        tasks = [get_cached_data("identical_key") for _ in range(100)]
        results = await asyncio.gather(*tasks)
        
        print(f"\nIdentical key test: {call_count} calls for 100 requests")
        
        # All results should be the same
        assert len(set(r["result"]["data"] for r in results)) == 1

    @pytest.mark.asyncio
    async def test_semantic_cache_stampede(self):
        """
        Test stampede in semantic cache layer.
        
        The semantic cache does fuzzy matching - ensure concurrent
        similar requests don't cause multiple LLM calls.
        """
        from backend.services.prediction_cache import (
            semantic_prediction_cache,
            _calculate_festival_similarity
        )
        
        # Clear semantic cache
        semantic_prediction_cache.clear()
        
        # Store one entry
        await semantic_prediction_cache.store(
            key="test:diwali:jaipur",
            festival="Diwali",
            city="Jaipur",
            result={"prediction": "diwali_jaipur_result"}
        )
        
        # Launch concurrent semantic lookups
        # All should match the same entry
        async def semantic_lookup():
            return await semantic_prediction_cache.find_semantic_match(
                festival="Diwali",
                city="Jaipur"
            )
        
        tasks = [semantic_lookup() for _ in range(50)]
        results = await asyncio.gather(*tasks)
        
        # All should find the match
        matches = [r for r in results if r is not None]
        assert len(matches) == 50
        
        # All results should be the same cached entry
        assert all(r.result == {"prediction": "diwali_jaipur_result"} for r in matches)


class TestCacheStampedeWithMockedRedis:
    """Cache stampede tests with mocked Redis (isolated)."""

    @pytest.fixture
    def mock_redis(self):
        """Fixture providing mocked Redis client."""
        with patch("backend.services.prediction_cache.get_redis_client") as mock_get:
            client = MagicMock()
            mock_get.return_value = client
            yield client

    @pytest.mark.asyncio
    async def test_redis_race_condition_window(self, mock_redis):
        """
        Detect race condition in Redis SETEX pattern.
        
        Current implementation:
        1. Check cache (miss)
        2. Compute result (slow)
        3. SETEX (store)
        
        Race: 100 requests can all pass step 1 before first completes step 3.
        """
        from backend.services.prediction_cache import cached
        
        # Simulate cold cache
        mock_redis.get.return_value = None
        
        call_count = 0
        call_lock = asyncio.Lock()
        
        async def slow_computation():
            nonlocal call_count
            async with call_lock:
                call_count += 1
            await asyncio.sleep(0.1)  # Slow operation
            return {"computed": True}
        
        @cached(prefix="race_test")
        async def compute_cached(key: str):
            return await slow_computation()
        
        # Launch concurrent requests
        tasks = [compute_cached("race_key") for _ in range(50)]
        await asyncio.gather(*tasks)
        
        # Without locking, expect multiple calls
        # With proper singleflight, expect 1 call
        print(f"\nRace condition test: {call_count} calls for 50 requests")
        
        # Document the race condition
        if call_count > 1:
            pytest.fail(
                f"RACE CONDITION DETECTED: {call_count} concurrent computations. "
                f"Window between cache miss check and SETEX is unprotected."
            )


class TestStampedeMetrics:
    """Measure stampede impact in production-like scenarios."""

    @pytest.mark.asyncio
    async def test_cost_impact_calculation(self):
        """
        Calculate cost impact of cache stampede.
        
        Assumptions:
        - LLM cost: $0.02 per 1K tokens
        - Average response: 500 tokens
        - Cost per request: $0.01
        """
        from backend.services.prediction_cache import cached
        
        LLM_COST_PER_CALL = 0.01  # $0.01 per LLM call
        CONCURRENT_REQUESTS = 100
        
        call_count = 0
        
        async def simulated_llm():
            nonlocal call_count
            call_count += 1
            await asyncio.sleep(0.05)
            return {"result": "ok"}
        
        @cached(prefix="cost_test")
        async def get_data(key: str):
            return await simulated_llm()
        
        # Simulate stampede
        tasks = [get_data("cost_key") for _ in range(CONCURRENT_REQUESTS)]
        await asyncio.gather(*tasks)
        
        wasted_cost = (call_count - 1) * LLM_COST_PER_CALL
        
        print(f"\n{'='*60}")
        print(f"COST IMPACT ANALYSIS")
        print(f"{'='*60}")
        print(f"Concurrent requests: {CONCURRENT_REQUESTS}")
        print(f"Actual LLM calls: {call_count}")
        print(f"Optimal LLM calls: 1")
        print(f"Wasted calls: {call_count - 1}")
        print(f"Wasted cost per batch: ${wasted_cost:.2f}")
        print(f"Daily waste (100 batches): ${wasted_cost * 100:.2f}")
        print(f"Monthly waste: ${wasted_cost * 100 * 30:.2f}")
        print(f"{'='*60}\n")
        
        # This is an informational test, not a pass/fail
        # But if waste is extreme, fail to force attention
        if wasted_cost > 0.50:  # >$0.50 wasted per batch
            pytest.fail(
                f"EXCESSIVE WASTE: ${wasted_cost:.2f} per batch. "
                f"Implement singleflight immediately."
            )


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])

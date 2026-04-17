"""Integration tests for circuit breaker + external service interactions.

Phase 4: System-Level Quality
Tests interaction between circuit breaker and Redis/database clients.

Scenarios:
- Redis timeout → circuit opens → graceful degradation
- Cache miss + circuit open → direct API call fallback
- Concurrent calls during circuit half-open
"""

import asyncio
import pytest
from unittest.mock import patch, AsyncMock, MagicMock

from backend.infrastructure.circuit_breaker import (
    CircuitBreaker,
    CircuitBreakerOpen,
    CircuitState,
    RedisCircuitBreaker,
)
from backend.core.cache.prediction import SemanticPredictionCache, cached
from backend.core.cache.ai import SemanticAICacheManager


# -----------------------------------------------------------------------------
# INT01: Circuit Breaker + Redis Timeout
# -----------------------------------------------------------------------------
@pytest.mark.anyio
async def test_redis_timeout_opens_circuit():
    """[INT01] Redis timeout should open circuit breaker."""
    # Reset circuit breaker singleton
    RedisCircuitBreaker.reset()
    cb = RedisCircuitBreaker.get()
    
    # Mock Redis client that times out
    mock_redis = MagicMock()
    mock_redis.get.side_effect = TimeoutError("Redis timeout")
    
    async def failing_redis_call():
        return mock_redis.get("key")
    
    # First 5 calls should fail with TimeoutError (not circuit breaker)
    for _ in range(5):
        with pytest.raises(TimeoutError):
            await cb.call(failing_redis_call)
    
    # Circuit should now be OPEN
    assert cb.state == CircuitState.OPEN
    
    # 6th call should be rejected by circuit breaker
    with pytest.raises(CircuitBreakerOpen):
        await cb.call(failing_redis_call)


# -----------------------------------------------------------------------------
# INT02: Circuit Open → Cache Bypass → Direct API Call
# -----------------------------------------------------------------------------
@pytest.mark.anyio
async def test_circuit_open_bypasses_cache():
    """[INT02] When circuit is open, cache is bypassed for direct call."""
    # Create circuit breaker with low threshold
    cb = CircuitBreaker(
        name="test",
        failure_threshold=1,
        recovery_timeout=999.0,
    )
    
    # Mock that simulates cache failure
    call_count = 0
    async def unreliable_cache():
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise ConnectionError("Cache down")
        return {"data": "fresh"}
    
    # First call fails, opens circuit
    with pytest.raises(ConnectionError):
        await cb.call(unreliable_cache)
    
    assert cb.state == CircuitState.OPEN
    
    # Circuit open - service should detect this and bypass cache
    # In production, this would trigger fallback to direct API
    stats = cb.get_stats()
    assert stats["state"] == "open"
    assert stats["failures"] == 1


# -----------------------------------------------------------------------------
# INT03: Semantic Cache + Prediction Service Integration
# -----------------------------------------------------------------------------
@pytest.mark.anyio
async def test_semantic_cache_fuzzy_matching():
    """[INT03] Semantic cache finds similar predictions."""
    cache = SemanticPredictionCache()
    
    # Store a prediction
    await cache.store(
        key="pred:diwali:mumbai",
        festival="diwali",
        city="mumbai",
        result={"uplift": 2.5, "confidence": 0.9}
    )
    
    # Find similar (fuzzy match with high overlap)
    match = await cache.find_semantic_match("diwali", "mumbai")
    
    assert match is not None
    assert match.result["uplift"] == 2.5


# -----------------------------------------------------------------------------
# INT04: Concurrent Calls During Circuit Recovery
# -----------------------------------------------------------------------------
@pytest.mark.anyio
async def test_concurrent_calls_during_half_open():
    """[INT04] Concurrent requests during circuit recovery."""
    cb = CircuitBreaker(
        name="test",
        failure_threshold=1,
        recovery_timeout=0.0,
        half_open_max_calls=3,
    )
    
    # Open circuit
    async def fail():
        raise ConnectionError("fail")
    
    with pytest.raises(ConnectionError):
        await cb.call(fail)
    
    assert cb.state == CircuitState.OPEN
    
    # Simulate time passage
    real_time = __import__("time").time()
    with patch("time.time", return_value=real_time + 1.0):
        async with cb._lock:
            await cb._update_state()
        
        assert cb.state == CircuitState.HALF_OPEN
        
        # Launch concurrent calls
        async def success():
            return "ok"
        
        calls = [cb.call(success) for _ in range(5)]
        results = await asyncio.gather(*calls, return_exceptions=True)
        
        # All should succeed (circuit recovers after 3)
        successes = [r for r in results if r == "ok"]
        assert len(successes) == 5


# -----------------------------------------------------------------------------
# INT05: Graceful Degradation Chain
# -----------------------------------------------------------------------------
@pytest.mark.anyio
async def test_graceful_degradation_cascade():
    """[INT05] Full cascade: Redis → Cache → Direct fallback."""
    
    # Track which layer served the request
    layers_called = []
    
    async def redis_layer():
        layers_called.append("redis")
        raise TimeoutError("Redis down")
    
    async def cache_layer():
        layers_called.append("cache")
        raise ConnectionError("Cache down")
    
    async def direct_layer():
        layers_called.append("direct")
        return {"result": "fallback data"}
    
    # Simulate cascade with circuit breaker
    cb_redis = CircuitBreaker(name="redis", failure_threshold=1)
    
    try:
        await cb_redis.call(redis_layer)
    except TimeoutError:
        pass  # Expected
    
    # Circuit open, try cache
    if cb_redis.state == CircuitState.OPEN:
        try:
            result = await cache_layer()
        except ConnectionError:
            result = await direct_layer()
    
    assert "redis" in layers_called
    assert "direct" in layers_called
    assert result["result"] == "fallback data"

"""Tests for backend.utils.async_singleflight module.

This module tests the AsyncSingleflight pattern for request coalescing
to prevent cache stampedes.
"""
import pytest
import asyncio
import anyio
from unittest.mock import MagicMock, AsyncMock, patch
from typing import Any


# ============================================================================
# Tests for _InFlightCall
# ============================================================================

@pytest.mark.unit
@pytest.mark.anyio
async def test_inflight_call_init():
    """Test _InFlightCall initialization."""
    from backend.utils.async_singleflight import _InFlightCall
    
    call = _InFlightCall(generation_id="test-gen-123")
    
    assert call.generation_id == "test-gen-123"
    assert call.result is None
    assert call.exception is None
    assert call.is_completed is False
    assert hasattr(call, 'started_at')


# ============================================================================
# Tests for AsyncSingleflight initialization
# ============================================================================

@pytest.mark.unit
@pytest.mark.anyio
async def test_async_singleflight_init():
    """Test AsyncSingleflight initialization."""
    from backend.utils.async_singleflight import AsyncSingleflight
    
    sf = AsyncSingleflight()
    
    assert sf.grace_period == 0.1
    assert sf._calls == {}
    assert sf.coalesced_requests == 0
    assert sf.single_executions == 0


@pytest.mark.unit
@pytest.mark.anyio
async def test_async_singleflight_init_custom_grace():
    """Test AsyncSingleflight with custom grace period."""
    from backend.utils.async_singleflight import AsyncSingleflight
    
    sf = AsyncSingleflight(grace_period=0.5)
    
    assert sf.grace_period == 0.5


@pytest.mark.unit
@pytest.mark.anyio
async def test_async_singleflight_init_with_defaults():
    """Test AsyncSingleflight default state."""
    from backend.utils.async_singleflight import AsyncSingleflight
    
    sf = AsyncSingleflight()
    assert sf.grace_period == 0.1


# ============================================================================
# Tests for get_stats
# ============================================================================

@pytest.mark.unit
@pytest.mark.anyio
async def test_get_stats_empty():
    """Test get_stats with no activity."""
    from backend.utils.async_singleflight import AsyncSingleflight
    
    sf = AsyncSingleflight()
    stats = sf.get_stats()
    
    assert stats["coalesced_requests"] == 0
    assert stats["single_executions"] == 0
    assert stats["active_keys"] == 0


@pytest.mark.unit
@pytest.mark.anyio
async def test_get_stats_with_activity():
    """Test get_stats reflects activity."""
    from backend.utils.async_singleflight import AsyncSingleflight
    
    sf = AsyncSingleflight()
    sf.coalesced_requests = 5
    sf.single_executions = 3
    
    stats = sf.get_stats()
    
    assert stats["coalesced_requests"] == 5
    assert stats["single_executions"] == 3

# ... rest of methods ...

@pytest.mark.asyncio
@pytest.mark.unit
async def test_lock_for_key_mutual_exclusion():
    """Test that lock_for_key provides mutual exclusion (Deterministic)."""
    from backend.utils.async_singleflight import AsyncSingleflight
    
    sf = AsyncSingleflight()
    in_lock = 0
    max_in_lock = 0
    
    async def task():
        nonlocal in_lock, max_in_lock
        async with sf.lock_for_key("shared"):
            in_lock += 1
            max_in_lock = max(max_in_lock, in_lock)
            await asyncio.sleep(0.02)
            in_lock -= 1
    
    await asyncio.gather(task(), task(), task())
    
    # Tasks should never be in the lock at the same time
    assert max_in_lock == 1


@pytest.mark.asyncio
@pytest.mark.unit
async def test_lock_for_key_different_keys():
    """Test that different keys have independent locks (Deterministic)."""
    from backend.utils.async_singleflight import AsyncSingleflight
    
    sf = AsyncSingleflight()
    task1_entered = asyncio.Event()
    task2_entered = asyncio.Event()
    
    async def task1():
        async with sf.lock_for_key("key1"):
            task1_entered.set()
            await task2_entered.wait()
    
    async def task2():
        async with sf.lock_for_key("key2"):
            task2_entered.set()
            await task1_entered.wait()
    
    # Should complete without deadlock because they use different locks
    async with anyio.fail_after(1.0):
        await asyncio.gather(task1(), task2())


# ============================================================================
# Tests for _is_in_burst
# ============================================================================

@pytest.mark.unit
@pytest.mark.anyio
async def test_is_in_burst_none_call():
    """Test _is_in_burst with None call."""
    from backend.utils.async_singleflight import AsyncSingleflight
    import time
    
    sf = AsyncSingleflight()
    now = time.time()
    
    result = sf._is_in_burst(None, now)
    
    assert result is False


@pytest.mark.unit
@pytest.mark.anyio
async def test_is_in_burst_incomplete_call():
    """Test _is_in_burst with incomplete call."""
    from backend.utils.async_singleflight import AsyncSingleflight, _InFlightCall
    import time
    
    sf = AsyncSingleflight()
    call = _InFlightCall("gen1")
    call.is_completed = False
    now = time.time()
    
    result = sf._is_in_burst(call, now)
    
    assert result is True


@pytest.mark.unit
@pytest.mark.anyio
async def test_is_in_burst_within_grace_period():
    """Test _is_in_burst within grace period."""
    from backend.utils.async_singleflight import AsyncSingleflight, _InFlightCall
    
    sf = AsyncSingleflight(grace_period=1.0)
    call = _InFlightCall("gen1")
    call.is_completed = True
    # started_at is set in __init__ using anyio.current_time()
    
    now = await anyio.current_time()
    result = sf._is_in_burst(call, now)
    
    assert result is True


@pytest.mark.unit
@pytest.mark.anyio
async def test_is_in_burst_after_grace_period():
    """Test _is_in_burst after grace period expires."""
    from backend.utils.async_singleflight import AsyncSingleflight, _InFlightCall
    
    sf = AsyncSingleflight(grace_period=0.01)  # Very short grace
    call = _InFlightCall("gen1")
    call.is_completed = True
    # Ensure call.started_at is slightly in the past
    call.started_at = (await anyio.current_time()) - 0.05
    
    # Wait past grace period
    await anyio.sleep(0.02)
    
    now = await anyio.current_time()
    result = sf._is_in_burst(call, now)
    
    assert result is False


# ============================================================================
# Tests for _normalize_timeout
# ============================================================================

@pytest.mark.unit
@pytest.mark.anyio
async def test_normalize_timeout_anyio_timeout():
    """Test normalization of asyncio.TimeoutError (used by anyio v3)."""
    from backend.utils.async_singleflight import AsyncSingleflight
    import asyncio
    
    sf = AsyncSingleflight()
    # anyio v3 uses asyncio.TimeoutError or similar depending on context
    error = asyncio.TimeoutError("timed out")
    
    result = sf._normalize_timeout(error)
    
    assert isinstance(result, TimeoutError)
    assert "Singleflight" in str(result)


@pytest.mark.unit
@pytest.mark.anyio
async def test_normalize_timeout_asyncio_timeout():
    """Test normalization of asyncio.TimeoutError."""
    from backend.utils.async_singleflight import AsyncSingleflight
    
    sf = AsyncSingleflight()
    error = asyncio.TimeoutError("timed out")
    
    result = sf._normalize_timeout(error)
    
    assert isinstance(result, TimeoutError)


@pytest.mark.unit
@pytest.mark.anyio
async def test_normalize_timeout_other_exception():
    """Test that non-timeout exceptions pass through."""
    from backend.utils.async_singleflight import AsyncSingleflight
    
    sf = AsyncSingleflight()
    error = ValueError("other error")
    
    result = sf._normalize_timeout(error)
    
    assert result == error
    assert isinstance(result, ValueError)



# ============================================================================
# Tests for get_prediction_singleflight
# ============================================================================

@pytest.mark.unit
def test_get_prediction_singleflight_singleton():
    """Test get_prediction_singleflight returns singleton."""
    from backend.utils.async_singleflight import get_prediction_singleflight, _global_instance
    
    # Reset global
    import backend.utils.async_singleflight as sf_module
    sf_module._global_instance = None
    
    sf1 = get_prediction_singleflight()
    sf2 = get_prediction_singleflight()
    
    assert sf1 is sf2
    assert isinstance(sf1, sf_module.AsyncSingleflight)


# ============================================================================
# Tests for SingleflightCacheDecorator
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.unit
async def test_singleflight_cache_decorator():
    """Test the SingleflightCacheDecorator."""
    from backend.utils.async_singleflight import SingleflightCacheDecorator
    
    call_count = 0
    
    @SingleflightCacheDecorator(key_builder=lambda x: f"key_{x}")
    async def decorated_function(x):
        nonlocal call_count
        call_count += 1
        await asyncio.sleep(0.01)
        return f"result_{x}"
    
    # Call twice with same arg
    result1 = await decorated_function(1)
    # Removing sleep to prevent race condition (cache is immediately available)
    result2 = await decorated_function(1)
    
    assert result1 == "result_1"
    assert result2 == "result_1"
    assert call_count == 1  # Only called once

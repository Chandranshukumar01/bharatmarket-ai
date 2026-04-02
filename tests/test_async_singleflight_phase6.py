"""Comprehensive tests for async_singleflight.py - Phase 6 coverage uplift.

Target: async_singleflight.py (221 lines, 19.08% -> 80%+)
"""

import pytest
import anyio
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch, ANY


# ============================================================================
# _InFlightCall Tests
# ============================================================================

class TestInFlightCall:
    """Tests for _InFlightCall class."""

    @pytest.mark.asyncio
    async def test_in_flight_call_creation(self):
        """Test creating _InFlightCall."""
        from backend.utils.async_singleflight import _InFlightCall
        
        call = _InFlightCall(generation_id="gen-123")
        
        assert call.generation_id == "gen-123"
        assert call.result is None
        assert call.exception is None
        assert call.is_completed is False
        assert isinstance(call.done, anyio.Event)
        assert call.created_at > 0
        assert call.completed_at is None


# ============================================================================
# AsyncSingleflight Tests
# ============================================================================

class TestAsyncSingleflightInit:
    """Tests for AsyncSingleflight initialization."""

    def test_initialization(self):
        """Test AsyncSingleflight initialization."""
        from backend.utils.async_singleflight import AsyncSingleflight
        
        sf = AsyncSingleflight(grace_seconds=0.05)
        
        assert sf.grace_seconds == 0.05
        assert sf._calls == {}
        assert sf.coalesced_requests == 0
        assert sf.single_executions == 0
        assert isinstance(sf._lock, anyio.Lock)

    def test_initialization_with_supervisor(self):
        """Test initialization with supervisor."""
        from backend.utils.async_singleflight import AsyncSingleflight
        
        mock_supervisor = MagicMock()
        sf = AsyncSingleflight(grace_seconds=0.05, supervisor=mock_supervisor)
        
        assert sf._supervisor == mock_supervisor


class TestAsyncSingleflightIsInBurst:
    """Tests for _is_in_burst method."""

    @pytest.mark.asyncio
    async def test_is_in_burst_none(self):
        """Test _is_in_burst with None call."""
        from backend.utils.async_singleflight import AsyncSingleflight
        
        sf = AsyncSingleflight()
        
        result = sf._is_in_burst(None, anyio.current_time())
        
        assert result is False

    @pytest.mark.asyncio
    async def test_is_in_burst_incomplete(self):
        """Test _is_in_burst with incomplete call."""
        from backend.utils.async_singleflight import AsyncSingleflight, _InFlightCall
        
        sf = AsyncSingleflight()
        call = _InFlightCall(generation_id="gen-1")
        call.is_completed = False
        
        result = sf._is_in_burst(call, anyio.current_time())
        
        assert result is True

    @pytest.mark.asyncio
    async def test_is_in_burst_completed_within_grace(self):
        """Test _is_in_burst with completed call within grace period."""
        from backend.utils.async_singleflight import AsyncSingleflight, _InFlightCall
        
        sf = AsyncSingleflight(grace_seconds=10.0)  # Long grace
        call = _InFlightCall(generation_id="gen-1")
        call.is_completed = True
        call.completed_at = anyio.current_time()
        
        result = sf._is_in_burst(call, anyio.current_time())
        
        assert result is True

    @pytest.mark.asyncio
    async def test_is_in_burst_completed_after_grace(self):
        """Test _is_in_burst with completed call after grace period."""
        from backend.utils.async_singleflight import AsyncSingleflight, _InFlightCall
        
        sf = AsyncSingleflight(grace_seconds=0.01)  # Short grace
        call = _InFlightCall(generation_id="gen-1")
        call.is_completed = True
        call.completed_at = anyio.current_time() - 0.1  # Long ago
        
        result = sf._is_in_burst(call, anyio.current_time())
        
        assert result is False


class TestAsyncSingleflightNormalizeTimeout:
    """Tests for _normalize_timeout method."""

    def test_normalize_anyio_timeout(self):
        """Test normalizing anyio.TimeoutError."""
        from backend.utils.async_singleflight import AsyncSingleflight
        
        sf = AsyncSingleflight()
        
        result = sf._normalize_timeout(anyio.TimeoutError("timeout"))
        
        assert isinstance(result, TimeoutError)
        assert "Singleflight" in str(result)

    def test_normalize_asyncio_timeout(self):
        """Test normalizing asyncio.TimeoutError."""
        from backend.utils.async_singleflight import AsyncSingleflight
        
        sf = AsyncSingleflight()
        
        result = sf._normalize_timeout(asyncio.TimeoutError("timeout"))
        
        assert isinstance(result, TimeoutError)

    def test_normalize_other_exception(self):
        """Test normalizing other exception types."""
        from backend.utils.async_singleflight import AsyncSingleflight
        
        sf = AsyncSingleflight()
        
        original = ValueError("test error")
        result = sf._normalize_timeout(original)
        
        assert result is original


class TestAsyncSingleflightGetKeyLock:
    """Tests for _get_key_lock method."""

    @pytest.mark.asyncio
    async def test_get_key_lock_creates_new(self):
        """Test _get_key_lock creates new lock for new key."""
        from backend.utils.async_singleflight import AsyncSingleflight
        
        sf = AsyncSingleflight()
        
        lock = await sf._get_key_lock("test_key")
        
        assert isinstance(lock, anyio.Lock)
        assert sf._key_locks["test_key"] is lock

    @pytest.mark.asyncio
    async def test_get_key_lock_returns_existing(self):
        """Test _get_key_lock returns existing lock."""
        from backend.utils.async_singleflight import AsyncSingleflight
        
        sf = AsyncSingleflight()
        
        lock1 = await sf._get_key_lock("test_key")
        lock2 = await sf._get_key_lock("test_key")
        
        assert lock1 is lock2


class TestAsyncSingleflightDo:
    """Tests for do method."""

    @pytest.mark.asyncio
    async def test_do_sync_function(self):
        """Test do with sync function."""
        from backend.utils.async_singleflight import AsyncSingleflight
        
        sf = AsyncSingleflight()
        
        def sync_fn():
            return "result"
        
        result = await sf.do("key1", sync_fn)
        
        assert result == "result"
        assert sf.single_executions == 1

    @pytest.mark.asyncio
    async def test_do_async_function(self):
        """Test do with async function."""
        from backend.utils.async_singleflight import AsyncSingleflight
        
        sf = AsyncSingleflight()
        
        async def async_fn():
            return "async_result"
        
        result = await sf.do("key2", async_fn)
        
        assert result == "async_result"
        assert sf.single_executions == 1

    @pytest.mark.asyncio
    async def test_do_exception_handling(self):
        """Test do handles exceptions properly."""
        from backend.utils.async_singleflight import AsyncSingleflight
        
        sf = AsyncSingleflight()
        
        def failing_fn():
            raise ValueError("test error")
        
        with pytest.raises(ValueError) as exc_info:
            await sf.do("key3", failing_fn)
        
        assert "test error" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_do_coalescing(self):
        """Test request coalescing."""
        from backend.utils.async_singleflight import AsyncSingleflight
        
        sf = AsyncSingleflight(grace_seconds=0.1)
        call_count = 0
        
        async def slow_fn():
            nonlocal call_count
            call_count += 1
            await anyio.sleep(0.05)
            return f"result_{call_count}"
        
        # Launch multiple concurrent requests for same key
        results = await asyncio.gather(
            sf.do("shared_key", slow_fn),
            sf.do("shared_key", slow_fn),
            sf.do("shared_key", slow_fn)
        )
        
        # All should get same result (single execution)
        assert call_count == 1
        assert sf.coalesced_requests == 2
        assert all(r == results[0] for r in results)

    @pytest.mark.asyncio
    async def test_do_different_keys(self):
        """Test different keys execute separately."""
        from backend.utils.async_singleflight import AsyncSingleflight
        
        sf = AsyncSingleflight()
        call_count = 0
        
        def fn():
            nonlocal call_count
            call_count += 1
            return f"result_{call_count}"
        
        result1 = await sf.do("key_a", fn)
        result2 = await sf.do("key_b", fn)
        
        assert call_count == 2
        assert result1 == "result_1"
        assert result2 == "result_2"


class TestAsyncSingleflightSchedulePurge:
    """Tests for _schedule_purge method."""

    @pytest.mark.asyncio
    async def test_schedule_purge_with_supervisor(self):
        """Test purge scheduling with supervisor."""
        from backend.utils.async_singleflight import AsyncSingleflight, _InFlightCall
        
        mock_supervisor = MagicMock()
        mock_supervisor.spawn = MagicMock()
        
        sf = AsyncSingleflight(grace_seconds=0.01, supervisor=mock_supervisor)
        
        call = _InFlightCall(generation_id="gen-1")
        sf._calls["test_key"] = call
        
        await sf._schedule_purge("test_key", "gen-1")
        
        mock_supervisor.spawn.assert_called_once()

    @pytest.mark.asyncio
    async def test_schedule_purge_without_supervisor(self):
        """Test purge scheduling without supervisor."""
        from backend.utils.async_singleflight import AsyncSingleflight, _InFlightCall
        
        sf = AsyncSingleflight(grace_seconds=0.01)
        
        call = _InFlightCall(generation_id="gen-1")
        sf._calls["test_key"] = call
        
        # Should not raise when no supervisor
        await sf._schedule_purge("test_key", "gen-1")


# ============================================================================
# Integration Tests
# ============================================================================

class TestAsyncSingleflightIntegration:
    """Integration tests for AsyncSingleflight."""

    @pytest.mark.asyncio
    async def test_stress_test(self):
        """Stress test with many concurrent requests."""
        from backend.utils.async_singleflight import AsyncSingleflight
        
        sf = AsyncSingleflight(grace_seconds=0.05)
        call_count = 0
        
        async def slow_fn():
            nonlocal call_count
            call_count += 1
            await anyio.sleep(0.01)
            return "shared_result"
        
        # Launch 10 concurrent requests
        results = await asyncio.gather(*[
            sf.do("stress_key", slow_fn)
            for _ in range(10)
        ])
        
        # Should only execute once
        assert call_count == 1
        assert all(r == "shared_result" for r in results)
        assert sf.coalesced_requests == 9

    @pytest.mark.asyncio
    async def test_sequential_calls_same_key(self):
        """Test sequential calls with same key."""
        from backend.utils.async_singleflight import AsyncSingleflight
        
        sf = AsyncSingleflight(grace_seconds=0.01)  # Short grace
        call_count = 0
        
        def fn():
            nonlocal call_count
            call_count += 1
            return f"result_{call_count}"
        
        # First call
        result1 = await sf.do("seq_key", fn)
        
        # Wait for grace to expire
        await anyio.sleep(0.02)
        
        # Second call (should execute again)
        result2 = await sf.do("seq_key", fn)
        
        assert call_count == 2
        assert result1 == "result_1"
        assert result2 == "result_2"

    @pytest.mark.asyncio
    async def test_exception_propagation(self):
        """Test exception propagation to all waiters."""
        from backend.utils.async_singleflight import AsyncSingleflight
        
        sf = AsyncSingleflight()
        
        async def failing_fn():
            await anyio.sleep(0.01)
            raise ValueError("shared error")
        
        # Multiple waiters should all receive the exception
        with pytest.raises(ValueError) as exc_info:
            await asyncio.gather(
                sf.do("fail_key", failing_fn),
                sf.do("fail_key", failing_fn),
                sf.do("fail_key", failing_fn),
                return_exceptions=False
            )
        
        assert "shared error" in str(exc_info.value)

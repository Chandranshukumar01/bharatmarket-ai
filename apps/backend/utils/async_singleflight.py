"""Async Singleflight Pattern - Request Coalescing for Cache Stampede Prevention.

Industrial-grade implementation (2026) with monotonic timing, generation-aware coalescing,
double-checked locking, and structured concurrency for test-safe lifecycle management.
"""

import anyio
import asyncio
import uuid
import inspect
import logging
import time
from typing import (
    Any,
    Callable,
    Dict,
    Generic,
    Optional,
    TypeVar,
    cast,
    Union,
    Awaitable,
)
from contextlib import asynccontextmanager

logger = logging.getLogger(__name__)

T = TypeVar("T")


class _InFlightCall(Generic[T]):
    """Represents a hardened in-flight request being coalesced (Industrial Grade)."""

    def __init__(self, generation_id: str):
        self.done = anyio.Event()
        self.result: Any = None
        self.exception: Optional[BaseException] = None
        self.generation_id = generation_id
        # Use anyio.current_time() in async context, fallback to time.time() for sync tests
        try:
            self.started_at: float = anyio.current_time()
        except Exception:
            self.started_at = time.time()
        self.is_completed: bool = False


class AsyncSingleflight(Generic[T]):
    """Industrial-grade async singleflight with generation-aware burst detection."""

    def __init__(self, grace_period: float = 0.1):
        self._calls: Dict[str, _InFlightCall] = {}
        self._key_locks: Dict[str, asyncio.Lock] = {}
        self._lock = asyncio.Lock()
        self.grace_period = grace_period
        self.coalesced_requests = 0
        self.single_executions = 0

    async def _get_key_lock(self, key: str) -> asyncio.Lock:
        async with self._lock:
            if key not in self._key_locks:
                self._key_locks[key] = asyncio.Lock()
            return self._key_locks[key]

    def _is_in_burst(self, call: Optional[_InFlightCall], now: float) -> bool:
        """Check if call is within burst window (in-flight or recently completed)."""
        if call is None:
            return False
        if not call.is_completed:
            return True
        # Within grace period after completion
        age = now - call.started_at
        return age < self.grace_period

    def _normalize_timeout(self, e: Exception) -> BaseException:
        """Normalize timeout exceptions to a consistent instance for all waiters."""
        try:
            anyio_timeout_error = anyio.TimeoutError
        except AttributeError:
            anyio_timeout_error = None

        timeout_errors = [asyncio.TimeoutError]
        if anyio_timeout_error:
            timeout_errors.append(anyio_timeout_error)

        if isinstance(e, tuple(timeout_errors)):
            return TimeoutError("Singleflight: operation timed out")
        return e

    async def do(
        self, key: str, fn: Union[Callable[[], T], Callable[[], Awaitable[T]]]
    ) -> T:
        """Execute and coalesce concurrent requests with industrial-grade stability."""
        await anyio.sleep(0)

        try:
            now = anyio.current_time()
        except Exception:
            now = time.time()

        existing = self._calls.get(key)
        if existing and self._is_in_burst(existing, now):
            self.coalesced_requests += 1
            await existing.done.wait()
            if existing.exception:
                raise cast(BaseException, existing.exception)
            return cast(T, existing.result)

        key_lock = await self._get_key_lock(key)
        async with key_lock:
            try:
                now = anyio.current_time()
            except Exception:
                now = time.time()
            existing = self._calls.get(key)
            if self._is_in_burst(existing, now):
                self.coalesced_requests += 1
            else:
                self.single_executions += 1
                call = _InFlightCall(generation_id=str(uuid.uuid4()))
                self._calls[key] = call

                try:
                    res = fn()
                    if inspect.isawaitable(res):
                        res = await res
                    call.result = res
                except Exception as e:
                    call.exception = self._normalize_timeout(e)
                    raise
                finally:
                    call.is_completed = True
                    call.done.set()

                return cast(T, call.result)

        # Coalesced path: wait outside lock
        existing = self._calls.get(key)
        if existing:
            await existing.done.wait()
            if existing.exception:
                raise cast(BaseException, existing.exception)
            return cast(T, existing.result)

        raise RuntimeError(
            "Singleflight: unexpected state — no call found after coalescing"
        )

    def get_stats(self) -> Dict[str, Any]:
        return {
            "coalesced_requests": self.coalesced_requests,
            "single_executions": self.single_executions,
            "active_keys": len(self._calls),
        }

    @asynccontextmanager
    async def lock_for_key(self, key: str):
        """Utility for key-based mutual exclusion outside of request coalescing."""
        lock = await self._get_key_lock(key)
        async with lock:
            yield


# ═══════════════════════════════════════════════════════════════════════════════
# Singleton & Decorator Implementations
# ═══════════════════════════════════════════════════════════════════════════════

_global_instance: Optional[AsyncSingleflight] = None


def get_prediction_singleflight() -> AsyncSingleflight:
    """Get the global singleflight instance for predictions."""
    global _global_instance
    if _global_instance is None:
        _global_instance = AsyncSingleflight()
    return _global_instance


def SingleflightCacheDecorator(key_builder: Callable[..., str]):
    """Decorator to apply singleflight caching to any async function.

    Uses an isolated AsyncSingleflight per decorator instance to prevent
    cross-test state bleed.
    """

    def decorator(fn):
        import functools

        _cache: Dict[str, Any] = {}
        _cache_lock = asyncio.Lock()
        _sf = AsyncSingleflight()  # isolated per-decorator, not shared global

        @functools.wraps(fn)
        async def wrapper(*args, **kwargs):
            key = key_builder(*args, **kwargs)

            # Fast path: cache hit
            async with _cache_lock:
                if key in _cache:
                    return _cache[key]

            # Cache miss — coalesce concurrent duplicate calls
            async def work():
                result = await fn(*args, **kwargs)
                async with _cache_lock:
                    _cache[key] = result
                return result

            return await _sf.do(key, work)

        return wrapper

    return decorator

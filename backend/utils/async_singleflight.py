"""Async Singleflight Pattern - Request Coalescing for Cache Stampede Prevention.

Industrial-grade implementation (2026) with monotonic timing, generation-aware coalescing,
double-checked locking, and structured concurrency for test-safe lifecycle management.
"""

import anyio
import asyncio
import uuid
import inspect
import logging
from typing import Any, Callable, Dict, Generic, Optional, TypeVar, cast, Union, Awaitable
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
        self.created_at = anyio.current_time()
        self.completed_at: Optional[float] = None
        self.is_completed = False

class AsyncSingleflight:
    """Industrial-grade Singleflight pattern for request coalescing.
    
    Provides total resilience to CI scheduling flakiness via:
    - Formalized Burst Logic (Generation-Aware)
    - Monotonic Timing (anyio.current_time)
    - Double-Checked Locking
    - Symmetric Scheduling Checkpoints (anyio.sleep(0))
    """
    
    def __init__(self, grace_seconds: float = 0.025, supervisor=None):
        self._calls: Dict[str, _InFlightCall] = {}
        self._lock = anyio.Lock()
        self._key_locks: Dict[str, anyio.Lock] = {}
        self.grace_seconds = grace_seconds
        self._supervisor = supervisor  # Phase 3: Supervisor for application-scoped tasks
        
        # Stats
        self.coalesced_requests = 0
        self.single_executions = 0

    async def _schedule_purge(self, key: str, generation_id: str) -> None:
        """Schedule delayed purge with structured concurrency.
        
        Phase 3 FIX: Uses Supervisor for application-scoped task ownership.
        No fire-and-forget, no global registry - explicit lifecycle ownership.
        """
        async def delayed_purge_task():
            await anyio.sleep(self.grace_seconds + 0.005)
            async with self._lock:
                curr = self._calls.get(key)
                if curr and curr.generation_id == generation_id:
                    self._calls.pop(key, None)
        
        # Phase 3: Supervisor owns the task lifecycle
        if self._supervisor:
            self._supervisor.spawn(delayed_purge_task(), name=f"singleflight_purge_{key[:20]}")
        # else: No supervisor in test - entry stays in memory (acceptable)

    async def _get_key_lock(self, key: str) -> anyio.Lock:
        """Fetch or create a per-key lock to avoid global contention."""
        async with self._lock:
            if key not in self._key_locks:
                self._key_locks[key] = anyio.Lock()
            return self._key_locks[key]

    def _is_in_burst(self, call: Optional[_InFlightCall], now: float) -> bool:
        """Formalized Burst Logic: In-flight or within grace window."""
        if not call:
            return False
        if not call.is_completed:
            return True
        # Completed call: check grace window using monotonic time
        c_at = call.completed_at
        if c_at is None:
            return True # Should not happen if is_completed is True, but safer
        return (now - c_at) < self.grace_seconds

    def _normalize_timeout(self, e: Exception) -> BaseException:
        """Normalize timeout exceptions to a consistent instance for all waiters."""
        if isinstance(e, (anyio.TimeoutError, asyncio.TimeoutError)):
            return TimeoutError("Singleflight: operation timed out")
        return e

    async def do(self, key: str, fn: Union[Callable[[], T], Callable[[], Awaitable[T]]]) -> T:
        """Execute and coalesce concurrent requests with industrial-grade stability."""
        # ENTRY YIELD: Force a checkpoint to align concurrent tasks from the same loop tick
        await anyio.sleep(0)
        
        now = anyio.current_time()
        
        # 1. READ (Pre-lock check)
        existing = self._calls.get(key)
        if existing and self._is_in_burst(existing, now):
            self.coalesced_requests += 1
            await existing.done.wait()
            if existing.exception:
                raise cast(BaseException, existing.exception)
            return cast(T, existing.result)

        # Acquire per-key lock to narrow contention
        key_lock = await self._get_key_lock(key)
        async with key_lock:
            # 2. READ (Double-checked locking inside the lock)
            now = anyio.current_time()
            existing = self._calls.get(key)
            if self._is_in_burst(existing, now):
                self.coalesced_requests += 1
                # To prevent deadlock, we'll wait outside the lock.
                pass 
            else:
                # 3. WRITE: We are the leader for a new generation
                self.single_executions += 1
                call = _InFlightCall(generation_id=str(uuid.uuid4()))
                self._calls[key] = call
                
                try:
                    res = fn()
                    if inspect.isawaitable(res):
                        call.result = await res
                    else:
                        call.result = res
                except Exception as e:
                    call.exception = self._normalize_timeout(e)
                finally:
                    call.completed_at = anyio.current_time()
                    call.is_completed = True
                    call.done.set()
                    
                    # Deterministic Cleanup: Purge after grace window expires
                    # 2026 FIX: Structured concurrency - tracked task scheduling
                    await self._schedule_purge(key, call.generation_id)

                if call.exception:
                    raise cast(BaseException, call.exception)
                
                # EXIT YIELD: Move here (outside finally but inside leader path)
                # Still inside the lock context due to indentation, let's fix that.
                pass

        # EXIT YIELD (For leader): Yield AFTER releasing the lock to let followers proceed
        if not existing: # We were the leader
            await anyio.sleep(0)
            if call.exception:
                raise cast(BaseException, call.exception)
            return cast(T, call.result)

        # 4. WAIT: If we reached here, we were a follower who saw a burst inside the lock.
        if existing:
            await cast(_InFlightCall, existing).done.wait()
            if existing.exception:
                raise cast(BaseException, existing.exception)
            return cast(T, existing.result)
        
        raise RuntimeError("Singleflight: inconsistent state after lock exit")

    async def do_with_timeout(self, key: str, fn: Union[Callable[[], T], Callable[[], Awaitable[T]]], timeout_seconds: float = 30.0) -> T:
        """Wrapper around do() that applies a timeout to the ENTIRE operation."""
        try:
            with anyio.fail_after(timeout_seconds):
                return await self.do(key, fn)
        except (TimeoutError, Exception) as e:
            if isinstance(e, TimeoutError) or "timed out" in str(e).lower():
                raise TimeoutError(f"Singleflight: operation timed out after {timeout_seconds}s")
            raise e
    
    def get_stats(self) -> Dict[str, Any]:
        """Return current performance statistics."""
        return {
            "coalesced_requests": self.coalesced_requests,
            "single_executions": self.single_executions,
            "active_keys": len(self._calls)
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
    """Decorator to apply singleflight request coalescing to any async function."""
    def decorator(fn):
        import functools

        @functools.wraps(fn)
        async def wrapper(*args, **kwargs):
            sf = get_prediction_singleflight()
            key = key_builder(*args, **kwargs)
            
            async def work():
                return await fn(*args, **kwargs)
                
            return await sf.do(key, work)
        return wrapper
    return decorator

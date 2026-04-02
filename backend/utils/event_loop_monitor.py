"""2026 Event Loop Lag Monitor - Detect blocking operations in production.

Usage:
    from backend.utils.event_loop_monitor import EventLoopMonitor, monitor_loop_lag
    
    # Start monitoring
    monitor = EventLoopMonitor(warning_threshold_ms=50)
    monitor.start()
    
    # Check stats
    stats = monitor.get_stats()
    print(f"Max lag: {stats['max_lag_ms']}ms")
    
    # Or use decorator
    @monitor_loop_lag(threshold_ms=50)
    async def my_function():
        pass
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Optional, Callable, Dict, Any
from functools import wraps

logger = logging.getLogger(__name__)


@dataclass
class LagSample:
    """Single lag measurement."""
    timestamp: float
    lag_ms: float
    context: str = ""


class EventLoopMonitor:
    """Monitor event loop health by measuring scheduling delays.
    
    2026 Industrial Standard: Detect blocking operations in production.
    
    How it works:
    1. Schedules a no-op coroutine
    2. Measures time between schedule and execution
    3. High lag = event loop is blocked
    
    Usage:
        monitor = EventLoopMonitor(warning_threshold_ms=50)
        monitor.start()  # Starts background monitoring
        
        # Later...
        stats = monitor.get_stats()
        if stats['max_lag_ms'] > 100:
            logger.error(f"Event loop blocked for {stats['max_lag_ms']}ms!")
    """
    
    def __init__(self, 
                 warning_threshold_ms: float = 50.0,
                 sampling_interval_ms: float = 100.0,
                 max_samples: int = 1000):
        """Initialize monitor.
        
        Args:
            warning_threshold_ms: Log warning if lag exceeds this
            sampling_interval_ms: How often to sample (lower = more accurate)
            max_samples: Keep last N samples for stats
        """
        self.warning_threshold_ms = warning_threshold_ms
        self.sampling_interval_ms = sampling_interval_ms
        self.max_samples = max_samples
        
        self._samples: list[LagSample] = []
        self._monitoring = False
        self._task: Optional[asyncio.Task] = None
        self._lock = asyncio.Lock()
        
    async def start(self):
        """Start background monitoring."""
        if self._monitoring:
            return
            
        self._monitoring = True
        self._task = asyncio.create_task(
            self._monitor_loop(),
            name="event_loop_monitor"
        )
        logger.info(f"Event loop monitoring started (threshold={self.warning_threshold_ms}ms)")
        
    async def stop(self):
        """Stop monitoring."""
        self._monitoring = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        logger.info("Event loop monitoring stopped")
        
    async def _monitor_loop(self):
        """Background loop that measures event loop lag."""
        while self._monitoring:
            try:
                await self._measure_lag()
                await asyncio.sleep(self.sampling_interval_ms / 1000)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.debug(f"Monitor loop error: {e}")
                await asyncio.sleep(1)
                
    async def _measure_lag(self):
        """Measure current event loop lag."""
        start = time.perf_counter()
        
        # This should execute immediately if loop is healthy
        # If loop is blocked, this gets delayed
        await asyncio.sleep(0)  # Yield control
        
        end = time.perf_counter()
        lag_ms = (end - start) * 1000
        
        # Subtract the sleep time (approximately)
        lag_ms -= 0.1  # asyncio.sleep(0) takes ~0.1ms
        
        if lag_ms < 0:
            lag_ms = 0
            
        async with self._lock:
            sample = LagSample(
                timestamp=start,
                lag_ms=lag_ms,
                context=""
            )
            self._samples.append(sample)
            
            # Keep only last N samples
            if len(self._samples) > self.max_samples:
                self._samples = self._samples[-self.max_samples:]
        
        # Log warning if lag is high
        if lag_ms > self.warning_threshold_ms:
            logger.warning(
                f"EVENT_LOOP_LAG: {lag_ms:.1f}ms "
                f"(threshold={self.warning_threshold_ms}ms) - "
                f"Event loop is blocked!"
            )
            
    def get_stats(self) -> Dict[str, Any]:
        """Get lag statistics.
        
        Returns:
            Dict with min/max/avg/p99 lag in milliseconds
        """
        if not self._samples:
            return {
                "sample_count": 0,
                "min_lag_ms": 0,
                "max_lag_ms": 0,
                "avg_lag_ms": 0,
                "p95_lag_ms": 0,
                "p99_lag_ms": 0,
            }
            
        lags = [s.lag_ms for s in self._samples]
        lags.sort()
        
        n = len(lags)
        p95_idx = int(n * 0.95)
        p99_idx = int(n * 0.99)
        
        return {
            "sample_count": n,
            "min_lag_ms": min(lags),
            "max_lag_ms": max(lags),
            "avg_lag_ms": sum(lags) / n,
            "p95_lag_ms": lags[min(p95_idx, n-1)],
            "p99_lag_ms": lags[min(p99_idx, n-1)],
        }
        
    def get_recent_high_lags(self, threshold_ms: float, limit: int = 10) -> list[LagSample]:
        """Get recent lag samples that exceeded threshold."""
        return [
            s for s in self._samples 
            if s.lag_ms > threshold_ms
        ][-limit:]


# Global monitor instance
_global_monitor: Optional[EventLoopMonitor] = None


async def start_global_monitor(warning_threshold_ms: float = 50.0):
    """Start global event loop monitoring."""
    global _global_monitor
    _global_monitor = EventLoopMonitor(warning_threshold_ms=warning_threshold_ms)
    await _global_monitor.start()


def get_global_monitor() -> Optional[EventLoopMonitor]:
    """Get global monitor instance."""
    return _global_monitor


def monitor_loop_lag(threshold_ms: float = 50.0, context: str = ""):
    """Decorator to monitor event loop lag for a specific function.
    
    Usage:
        @monitor_loop_lag(threshold_ms=50)
        async def my_handler():
            # If event loop was blocked before this runs, it will be logged
            pass
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            start = time.perf_counter()
            await asyncio.sleep(0)  # Check loop health
            lag_ms = (time.perf_counter() - start) * 1000 - 0.1
            
            if lag_ms > threshold_ms:
                ctx = f" [{context}]" if context else ""
                logger.warning(
                    f"EVENT_LOOP_LAG{ctx}: {lag_ms:.1f}ms before {func.__name__}"
                )
                
            return await func(*args, **kwargs)
        return wrapper
    return decorator


async def check_loop_health(threshold_ms: float = 50.0) -> tuple[bool, float]:
    """Quick health check - returns (healthy, lag_ms).
    
    Usage:
        healthy, lag = await check_loop_health()
        if not healthy:
            logger.error(f"Event loop lag: {lag}ms")
    """
    start = time.perf_counter()
    await asyncio.sleep(0)
    lag_ms = (time.perf_counter() - start) * 1000 - 0.1
    return lag_ms < threshold_ms, max(0, lag_ms)

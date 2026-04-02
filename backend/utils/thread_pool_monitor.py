"""2026 Thread Pool Saturation Monitor.

Detects when asyncio.to_thread() saturates the thread pool,
causing new tasks to queue up.

Usage:
    from backend.utils.thread_pool_monitor import ThreadPoolMonitor
    
    monitor = ThreadPoolMonitor(warning_threshold=0.8)
    monitor.start()
    
    # Check stats
    stats = monitor.get_stats()
    if stats['utilization'] > 0.9:
        logger.warning("Thread pool near saturation!")
"""

import asyncio
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Dict, Any, Optional
import threading

logger = logging.getLogger(__name__)


@dataclass
class PoolStats:
    """Thread pool statistics snapshot."""
    timestamp: float
    active_threads: int
    total_threads: int
    queue_size: int  # Estimated
    tasks_submitted: int = 0
    tasks_completed: int = 0
    
    @property
    def utilization(self) -> float:
        """Pool utilization ratio (0.0-1.0)."""
        if self.total_threads == 0:
            return 0.0
        return self.active_threads / self.total_threads
    
    @property
    def is_saturated(self) -> bool:
        """True if pool is at capacity with queued work."""
        return self.utilization >= 0.95 and self.queue_size > 0


class ThreadPoolMonitor:
    """Monitor thread pool health to detect saturation.
    
    2026 Industrial Standard: Prevent thread pool exhaustion when using
    asyncio.to_thread() for blocking operations.
    
    Key insight:
    - Default thread pool has limited workers (CPU count * 5)
    - Heavy use of to_thread() can exhaust pool
    - New tasks queue up, causing delays
    
    Detection:
    - Monitor active vs total threads
    - Track queue depth (via task timing)
    - Alert on high utilization
    
    Usage:
        monitor = ThreadPoolMonitor(
            warning_threshold=0.8,
            critical_threshold=0.95
        )
        await monitor.start()
        
        # Run your async code with to_thread()...
        
        stats = monitor.get_stats()
        if stats['is_saturated']:
            logger.error("Thread pool saturated - increase max_workers!")
    """
    
    def __init__(self,
                 warning_threshold: float = 0.8,
                 critical_threshold: float = 0.95,
                 sampling_interval_ms: float = 100.0):
        self.warning_threshold = warning_threshold
        self.critical_threshold = critical_threshold
        self.sampling_interval_ms = sampling_interval_ms
        
        self._samples: list[PoolStats] = []
        self._monitoring = False
        self._task: Optional[asyncio.Task] = None
        self._lock = asyncio.Lock()
        
        # Track task timing for queue estimation
        self._pending_tasks: Dict[int, float] = {}
        self._task_id_counter = 0
        
    async def start(self):
        """Start monitoring."""
        if self._monitoring:
            return
            
        self._monitoring = True
        self._task = asyncio.create_task(
            self._monitor_loop(),
            name="thread_pool_monitor"
        )
        logger.info("Thread pool monitoring started")
        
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
        logger.info("Thread pool monitoring stopped")
        
    async def _monitor_loop(self):
        """Background monitoring loop."""
        while self._monitoring:
            try:
                stats = await self._collect_stats()
                
                async with self._lock:
                    self._samples.append(stats)
                    # Keep last 100 samples
                    if len(self._samples) > 100:
                        self._samples = self._samples[-100:]
                
                # Alert on saturation
                if stats.utilization >= self.critical_threshold:
                    logger.error(
                        f"THREAD_POOL_CRITICAL: {stats.active_threads}/{stats.total_threads} "
                        f"threads active ({stats.utilization*100:.1f}%) - "
                        f"Pool is near exhaustion!"
                    )
                elif stats.utilization >= self.warning_threshold:
                    logger.warning(
                        f"THREAD_POOL_WARNING: {stats.active_threads}/{stats.total_threads} "
                        f"threads active ({stats.utilization*100:.1f}%)"
                    )
                
                await asyncio.sleep(self.sampling_interval_ms / 1000)
                
            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.debug(f"Monitor loop error: {e}")
                await asyncio.sleep(1)
    
    async def _collect_stats(self) -> PoolStats:
        """Collect current thread pool statistics."""
        # Get default executor info
        loop = asyncio.get_running_loop()
        
        # Default thread pool is created lazily
        # We can estimate by submitting a probe task
        active_threads = 0
        total_threads = 0
        
        try:
            # Try to get executor from loop
            # Note: This uses internal APIs and may not work on all Python versions
            executor = getattr(loop, '_default_executor', None)
            
            if executor and isinstance(executor, ThreadPoolExecutor):
                # Access internal state (may vary by Python version)
                try:
                    total_threads = executor._max_workers or 0
                    # Estimate active by checking thread states
                    # This is approximate
                    active_threads = len([
                        t for t in executor._threads 
                        if t.is_alive()
                    ]) if hasattr(executor, '_threads') else 0
                except AttributeError:
                    pass
        except Exception:
            pass
        
        # If we couldn't get executor info, estimate from probe
        if total_threads == 0:
            # Probe: submit instant task and measure response time
            probe_start = time.perf_counter()
            await asyncio.to_thread(lambda: None)
            probe_latency_ms = (time.perf_counter() - probe_start) * 1000
            
            # High latency suggests pool saturation
            if probe_latency_ms > 50:
                total_threads = 1  # Unknown, but saturated
                active_threads = 1
        
        # Estimate queue size from task tracking
        queue_size = len(self._pending_tasks)
        
        return PoolStats(
            timestamp=time.time(),
            active_threads=active_threads,
            total_threads=total_threads,
            queue_size=queue_size
        )
    
    async def track_task(self, coro) -> Any:
        """Track a task through execution for timing stats."""
        task_id = self._task_id_counter
        self._task_id_counter += 1
        
        submit_time = time.time()
        self._pending_tasks[task_id] = submit_time
        
        try:
            result = await coro
            return result
        finally:
            self._pending_tasks.pop(task_id, None)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get current statistics."""
        if not self._samples:
            return {
                "utilization": 0.0,
                "is_saturated": False,
                "active_threads": 0,
                "total_threads": 0,
                "queue_size": 0,
                "max_utilization": 0.0,
                "saturation_events": 0,
            }
        
        recent = self._samples[-10:]  # Last 10 samples
        
        utilizations = [s.utilization for s in recent]
        max_util = max(utilizations)
        avg_util = sum(utilizations) / len(utilizations)
        
        saturation_events = sum(1 for s in self._samples if s.is_saturated)
        
        latest = self._samples[-1]
        
        return {
            "utilization": round(avg_util, 3),
            "max_utilization": round(max_util, 3),
            "is_saturated": latest.is_saturated,
            "active_threads": latest.active_threads,
            "total_threads": latest.total_threads,
            "queue_size": latest.queue_size,
            "saturation_events": saturation_events,
            "sample_count": len(self._samples),
        }


def check_thread_pool_health() -> Dict[str, Any]:
    """Quick check of thread pool health.
    
    Returns dict with health status and recommendations.
    """
    import concurrent.futures
    
    # Get default executor max workers
    max_workers = (os.cpu_count() or 1) * 5
    
    return {
        "max_workers": max_workers,
        "cpu_count": os.cpu_count() or 1,
        "recommendation": (
            f"Default thread pool: {max_workers} workers. "
            f"If saturated, increase with: "
            f"loop.set_default_executor(ThreadPoolExecutor(max_workers=X))"
        ),
        "risk_level": "HIGH" if max_workers < 20 else "MEDIUM" if max_workers < 40 else "LOW",
    }


# Convenience function for quick checks
async def diagnose_thread_pool_issues() -> str:
    """Diagnose potential thread pool issues.
    
    Returns human-readable diagnosis.
    """
    monitor = ThreadPoolMonitor()
    await monitor.start()
    
    # Run for 1 second to collect samples
    await asyncio.sleep(1)
    
    stats = monitor.get_stats()
    await monitor.stop()
    
    if stats['is_saturated']:
        return (
            f"🚨 THREAD POOL SATURATED\n"
            f"   Utilization: {stats['utilization']*100:.1f}%\n"
            f"   Queue size: {stats['queue_size']}\n"
            f"   Action: Increase max_workers or reduce to_thread() usage"
        )
    elif stats['utilization'] > 0.8:
        return (
            f"⚠️  Thread pool near saturation\n"
            f"   Utilization: {stats['utilization']*100:.1f}%\n"
            f"   Monitor closely under load"
        )
    else:
        return (
            f"✅ Thread pool healthy\n"
            f"   Utilization: {stats['utilization']*100:.1f}%"
        )


# Import needed for check_thread_pool_health
import os

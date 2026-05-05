"""Bulkhead pattern for resource isolation.

Phase 2B FIX: Prevents one endpoint from exhausting all system resources.
Limits concurrent execution of expensive operations (campaign generation).
"""

import asyncio
import logging
from typing import Optional
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from collections import deque
import time

logger = logging.getLogger(__name__)


@dataclass
class BulkheadMetrics:
    """Metrics for bulkhead performance monitoring."""
    total_requests: int = 0
    accepted_requests: int = 0
    rejected_requests: int = 0
    queued_requests: int = 0
    queue_wait_times_ms: deque = field(default_factory=lambda: deque(maxlen=100))
    execution_times_ms: deque = field(default_factory=lambda: deque(maxlen=100))
    current_executing: int = 0
    current_queued: int = 0


class Bulkhead:
    """Bulkhead pattern implementation with semaphore and optional queue.
    
    Features:
    - Max concurrent execution limit
    - Optional queue with timeout
    - Metrics tracking
    - Graceful rejection when full
    """
    
    def __init__(
        self,
        name: str,
        max_concurrent: int = 10,
        max_queue: int = 20,
        queue_timeout: float = 5.0,
    ):
        self.name = name
        self.max_concurrent = max_concurrent
        self.max_queue = max_queue
        self.queue_timeout = queue_timeout
        
        # Semaphore for concurrent execution limit
        self._semaphore = asyncio.Semaphore(max_concurrent)
        
        # Queue tracking
        self._queue_size = 0
        self._queue_lock = asyncio.Lock()
        
        # Metrics
        self.metrics = BulkheadMetrics()
        
        logger.info(
            f"Bulkhead '{name}' initialized: "
            f"max_concurrent={max_concurrent}, max_queue={max_queue}"
        )
    
    @property
    def is_full(self) -> bool:
        """Check if bulkhead is at capacity (including queue)."""
        return (
            self.metrics.current_executing >= self.max_concurrent
            and self.metrics.current_queued >= self.max_queue
        )
    
    @asynccontextmanager
    async def acquire(self):
        """Acquire bulkhead slot with optional queueing.
        
        Usage:
            async with bulkhead.acquire():
                # Execute protected code
                result = await expensive_operation()
        """
        self.metrics.total_requests += 1
        queue_start = time.time()
        
        # Try to acquire semaphore with queue timeout
        acquired = False
        queued = False
        
        try:
            # Check if we need to queue
            if self._semaphore.locked():
                async with self._queue_lock:
                    if self._queue_size < self.max_queue:
                        self._queue_size += 1
                        self.metrics.current_queued += 1
                        self.metrics.queued_requests += 1
                        queued = True
                    else:
                        # Queue full - reject immediately
                        self.metrics.rejected_requests += 1
                        raise BulkheadFull(
                            f"Bulkhead '{self.name}' is full. "
                            f"Max concurrent: {self.max_concurrent}, "
                            f"Max queue: {self.max_queue}. "
                            f"Try again later."
                        )
            
            # Acquire semaphore (may wait if queued)
            try:
                await asyncio.wait_for(
                    self._semaphore.acquire(),
                    timeout=self.queue_timeout
                )
                acquired = True
                
                # Record queue wait time
                queue_wait_ms = (time.time() - queue_start) * 1000
                self.metrics.queue_wait_times_ms.append(queue_wait_ms)
                
                if queued:
                    async with self._queue_lock:
                        self._queue_size -= 1
                        self.metrics.current_queued -= 1
                
                self.metrics.accepted_requests += 1
                self.metrics.current_executing += 1
                
            except asyncio.TimeoutError:
                # Queue timeout
                if queued:
                    async with self._queue_lock:
                        self._queue_size -= 1
                        self.metrics.current_queued -= 1
                
                self.metrics.rejected_requests += 1
                raise BulkheadTimeout(
                    f"Bulkhead '{self.name}' queue timeout after {self.queue_timeout}s"
                )
            
            yield self
            
        finally:
            if acquired:
                self._semaphore.release()
                self.metrics.current_executing -= 1
    
    async def execute(self, coro):
        """Execute coroutine within bulkhead protection.
        
        Usage:
            result = await bulkhead.execute(expensive_operation())
        """
        async with self.acquire():
            exec_start = time.time()
            try:
                return await coro
            finally:
                exec_time_ms = (time.time() - exec_start) * 1000
                self.metrics.execution_times_ms.append(exec_time_ms)
    
    def get_metrics(self) -> dict:
        """Get current bulkhead metrics."""
        avg_queue_wait = (
            sum(self.metrics.queue_wait_times_ms) / len(self.metrics.queue_wait_times_ms)
            if self.metrics.queue_wait_times_ms else 0
        )
        avg_exec_time = (
            sum(self.metrics.execution_times_ms) / len(self.metrics.execution_times_ms)
            if self.metrics.execution_times_ms else 0
        )
        
        return {
            "name": self.name,
            "total_requests": self.metrics.total_requests,
            "accepted_requests": self.metrics.accepted_requests,
            "rejected_requests": self.metrics.rejected_requests,
            "queued_requests": self.metrics.queued_requests,
            "current_executing": self.metrics.current_executing,
            "current_queued": self.metrics.current_queued,
            "avg_queue_wait_ms": round(avg_queue_wait, 2),
            "avg_execution_time_ms": round(avg_exec_time, 2),
            "utilization": round(
                self.metrics.current_executing / self.max_concurrent * 100, 2
            ),
        }


class BulkheadFull(Exception):
    """Raised when bulkhead is at capacity."""
    pass


class BulkheadTimeout(Exception):
    """Raised when bulkhead queue times out."""
    pass


# Global bulkhead instances for critical endpoints

# Campaign generation bulkhead - limits concurrent expensive AI operations
campaign_generation_bulkhead = Bulkhead(
    name="campaign_generation",
    max_concurrent=5,  # Max 5 concurrent generation workflows
    max_queue=10,      # Queue up to 10 additional requests
    queue_timeout=10.0,  # Wait up to 10s in queue
)

# Analytics bulkhead - protects against heavy analytics queries
analytics_bulkhead = Bulkhead(
    name="analytics",
    max_concurrent=10,
    max_queue=20,
    queue_timeout=5.0,
)

# Webhook delivery bulkhead - prevents webhook floods from blocking API
webhook_bulkhead = Bulkhead(
    name="webhook_delivery",
    max_concurrent=20,
    max_queue=50,
    queue_timeout=3.0,
)

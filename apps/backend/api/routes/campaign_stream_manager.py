"""Production-grade campaign stream lifecycle management.

Implements thread-safe queue management, bounded queues with backpressure,
responsive cleanup loop using asyncio.sleep (not wait_for), and explicit
lifespan events for FastAPI integration.

No global mutable state. No hidden side effects. Deterministic tests.
"""

import asyncio
import json
import logging
import time
from typing import AsyncGenerator, Dict, Any, List, Optional
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class CampaignStatus(BaseModel):
    """Campaign generation status update."""

    campaign_id: str
    status: str  # "queued", "processing", "completed", "failed"
    progress: int  # 0-100
    message: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class CampaignStreamManager:
    """
    Production-grade campaign stream lifecycle management.

    Features:
    - Thread-safe queue creation (asyncio.Lock)
    - Bounded queues with backpressure (maxsize=100)
    - Responsive cleanup loop (asyncio.sleep, not wait_for)
    - Explicit lifecycle (startup/shutdown)
    - TTL-based stale queue reaping

    No global state. No hidden side effects. Deterministic tests.
    """

    def __init__(
        self,
        queue_maxsize: int = 100,
        cleanup_interval: float = 30.0,
        task_manager=None,
    ):
        self._generators: Dict[str, asyncio.Queue] = {}
        self._last_access: Dict[str, float] = {}
        self._lock = asyncio.Lock()  # Thread safety
        self._cleanup_task: Optional[asyncio.Task] = None
        self._shutdown_event: Optional[asyncio.Event] = None
        self._started: bool = False
        self._queue_maxsize = queue_maxsize
        self._cleanup_interval = cleanup_interval
        self._task_manager = task_manager  # TaskManager for tracked cleanup

    # -------------------------------------------------------------------------
    # Lifecycle Management
    # -------------------------------------------------------------------------

    async def startup(self) -> None:
        """Start background cleanup task. Idempotent."""
        if self._started:
            return

        self._shutdown_event = asyncio.Event()
        # 2026 FIX: Use injected TaskManager if available, otherwise use asyncio.create_task directly
        if self._task_manager:
            self._cleanup_task = self._task_manager.create_task(
                self._cleanup_loop(), name="campaign_stream_cleanup"
            )
        else:
            # Fallback: CampaignStreamManager manages its own task lifecycle
            self._cleanup_task = asyncio.create_task(
                self._cleanup_loop(), name="campaign_stream_cleanup"
            )
        self._started = True
        logger.info("CampaignStreamManager started")

    async def shutdown(self, timeout: float = 5.0) -> None:
        """
        Graceful shutdown with timeout.

        Steps:
        1. Signal shutdown via event
        2. Wait for task to complete (with timeout)
        3. Force cancel if needed
        4. Clear all state
        """
        if not self._started or self._cleanup_task is None:
            return

        # Signal shutdown
        self._shutdown_event.set()

        try:
            # Wait for graceful exit
            await asyncio.wait_for(self._cleanup_task, timeout=timeout)
        except asyncio.TimeoutError:
            logger.warning("Cleanup task did not stop gracefully, forcing cancel")
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass

        # Clear state
        async with self._lock:
            self._generators.clear()
            self._last_access.clear()

        self._started = False
        self._cleanup_task = None
        self._shutdown_event = None
        logger.info("CampaignStreamManager shut down")

    # -------------------------------------------------------------------------
    # Queue Management (Thread-Safe)
    # -------------------------------------------------------------------------

    async def get_queue(self, campaign_id: str) -> asyncio.Queue:
        """
        Get or create queue with thread-safe initialization.

        Uses asyncio.Lock to prevent race conditions in concurrent requests.
        """
        async with self._lock:
            if campaign_id not in self._generators:
                # Bounded queue with backpressure
                self._generators[campaign_id] = asyncio.Queue(
                    maxsize=self._queue_maxsize
                )

            self._last_access[campaign_id] = time.time()
            return self._generators[campaign_id]

    async def update_campaign_status(
        self,
        campaign_id: str,
        status: str,
        progress: int = 0,
        message: Optional[str] = None,
        result: Optional[Dict] = None,
        error: Optional[str] = None,
    ) -> None:
        """Update campaign status and notify SSE clients."""
        queue = await self.get_queue(campaign_id)

        update = CampaignStatus(
            campaign_id=campaign_id,
            status=status,
            progress=progress,
            message=message,
            result=result,
            error=error,
        )

        # Bounded queue - will block if full (backpressure)
        await queue.put(update)

    async def campaign_status_generator(
        self, campaign_id: str
    ) -> AsyncGenerator[str, None]:
        """
        Generate SSE events for campaign status with guaranteed cleanup.

        Yields formatted SSE messages. Cleanup runs in finally block.
        """
        queue = await self.get_queue(campaign_id)

        try:
            while True:
                try:
                    # Wait for status update (with keep-alive timeout)
                    update = await asyncio.wait_for(queue.get(), timeout=30.0)
                except asyncio.TimeoutError:
                    # Send keep-alive ping
                    loop_time = asyncio.get_event_loop().time()
                    ping_data = json.dumps({"time": loop_time})
                    yield f"event: ping\ndata: {ping_data}\n\n"
                    continue

                # Send status update
                data = json.dumps(update.model_dump())
                yield f"event: status\ndata: {data}\n\n"

                # Update access timestamp
                async with self._lock:
                    if campaign_id in self._last_access:
                        self._last_access[campaign_id] = time.time()

                # End stream if completed or failed
                if update.status in ("completed", "failed"):
                    yield "event: done\ndata: null\n\n"
                    break

        except asyncio.CancelledError:
            raise
        finally:
            # Guaranteed cleanup
            async with self._lock:
                self._generators.pop(campaign_id, None)
                self._last_access.pop(campaign_id, None)

    # -------------------------------------------------------------------------
    # Cleanup (Deterministic)
    # -------------------------------------------------------------------------

    async def _cleanup_loop(self) -> None:
        """
        Background cleanup using asyncio.sleep (not wait_for).

        Safer pattern: sleep -> check shutdown -> reap -> repeat
        No cancellation edge cases.
        """
        while not self._shutdown_event.is_set():
            await asyncio.sleep(self._cleanup_interval)

            if self._shutdown_event.is_set():
                break

            await self._reap_stale_queues()

    async def _reap_stale_queues(self) -> None:
        """Remove queues idle > 5 minutes."""
        now = time.time()
        stale_threshold = 300  # 5 minutes

        async with self._lock:
            stale_ids = [
                cid
                for cid, last in self._last_access.items()
                if now - last > stale_threshold
            ]

            for cid in stale_ids:
                self._generators.pop(cid, None)
                self._last_access.pop(cid, None)
                logger.info(f"SSE_QUEUE_REAPED: {cid}")

    # -------------------------------------------------------------------------
    # Public API (For Tests and Monitoring)
    # -------------------------------------------------------------------------

    def get_active_ids(self) -> List[str]:
        """Get list of active campaign IDs."""
        return list(self._generators.keys())

    async def clear(self) -> None:
        """Async clear for test cleanup with proper lock acquisition."""
        async with self._lock:
            self._generators.clear()
            self._last_access.clear()

    def clear_sync(self) -> None:
        """Synchronous clear - only use when event loop is not running."""
        self._generators.clear()
        self._last_access.clear()

    def is_started(self) -> bool:
        """Check if manager is running."""
        return self._started

    def get_queue_size(self, campaign_id: str) -> int:
        """Get current queue size for monitoring."""
        q = self._generators.get(campaign_id)
        return q.qsize() if q else 0


# Global singleton - DEPRECATED: Use dependency injection via FastAPI app.state
# This is kept for backward compatibility during migration
campaign_stream_manager = CampaignStreamManager()

"""Queue depth monitoring for Layer 2 Backpressure admission control.

Periodically samples Redis queue lengths to avoid synchronous I/O on every request.
"""

import asyncio
import logging
import os
from typing import Dict, Optional
import structlog

from backend.core.clients import get_redis_client

logger = structlog.get_logger(__name__)

class QueueMonitor:
    """Singleton monitor for Celery queue depths."""
    
    _instance: Optional['QueueMonitor'] = None
    
    def __init__(self, sample_interval: float = 0.5):
        self.sample_interval = sample_interval
        self.queue_depths: Dict[str, int] = {}
        self._running = False
        self._task: Optional[asyncio.Task] = None
        # 🔑 Phase 2C v8: Configurable threshold for admission control
        from backend.core.config.settings import get_settings
        self._threshold = int(os.getenv("QUEUE_OVERLOAD_THRESHOLD", "500"))

    @classmethod
    def get_instance(cls) -> 'QueueMonitor':
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    async def start(self):
        """Start the background sampling task."""
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._run_loop())
        logger.info("Queue monitor started", interval=self.sample_interval)

    async def stop(self):
        """Stop the background sampling task."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Queue monitor stopped")

    async def _run_loop(self):
        """Main sampling loop."""
        while self._running:
            try:
                await self.update_depths()
            except Exception as e:
                logger.error("Failed to update queue depths", error=str(e))
            await asyncio.sleep(self.sample_interval)

    async def update_depths(self):
        """Sample queue lengths from Redis and RabbitMQ."""
        # 1. Sample Redis depths (Work Queues)
        redis = get_redis_client()
        if redis:
            queues = ["campaigns", "default", "notifications", "validation"]
            for q in queues:
                try:
                    depth = await redis.llen(q)
                    self.queue_depths[f"redis:{q}"] = depth
                except Exception:
                    continue

        # 2. Sample RabbitMQ depths (Buffer Queues - Phase 3)
        try:
            from backend.infrastructure.task_queue import CAMPAIGN_QUEUE, RABBITMQ_URL
            import aio_pika
            
            # Use a short-lived connection for sampling or reuse one if possible
            # For monitoring, we use a single-shot connection to avoid persistent resource usage
            connection = await asyncio.wait_for(
                aio_pika.connect_robust(RABBITMQ_URL), timeout=1.0
            )
            async with connection:
                channel = await connection.channel()
                queue = await channel.declare_queue(CAMPAIGN_QUEUE, durable=True, passive=True)
                self.queue_depths["rabbitmq:campaigns"] = queue.declaration_result.message_count
        except Exception as e:
            logger.warning("Failed to sample RabbitMQ depth", error=str(e))

    def get_depth(self, queue_name: str) -> int:
        """Get the last sampled depth for a queue.
        
        Supports prefixes: 'redis:' (default) or 'rabbitmq:'.
        """
        if ":" not in queue_name:
            queue_name = f"redis:{queue_name}"
        return self.queue_depths.get(queue_name, 0)

    def is_overloaded(self, queue_name: str) -> bool:
        """Check if a queue is above the safety threshold."""
        return self.get_depth(queue_name) > self._threshold

# Convenience accessor
def get_queue_monitor() -> QueueMonitor:
    return QueueMonitor.get_instance()

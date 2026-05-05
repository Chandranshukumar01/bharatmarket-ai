"""Async RabbitMQ task queue for decoupled campaign generation.

Phase 3: Breaks cascade failure by removing Redis from critical path.
Uses durable queues with persistent messages for reliability.
"""

import os
import json
import asyncio
import logging
from typing import Dict, Any, Optional

import aio_pika

logger = logging.getLogger(__name__)

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@bharatmarket-rabbitmq:5672/")

# Queue configuration
CAMPAIGN_QUEUE = "campaign_generation_queue"
CAMPAIGN_EXCHANGE = "campaign_generation_exchange"


class TaskQueue:
    """Async RabbitMQ publisher with durability and timeout protection."""
    
    def __init__(self, url: str = RABBITMQ_URL):
        self.url = url
        self._connection: Optional[aio_pika.RobustConnection] = None
        self._channel: Optional[aio_pika.RobustChannel] = None
        self._exchange: Optional[aio_pika.RobustExchange] = None
        self._queue: Optional[aio_pika.RobustQueue] = None
        self._lock = asyncio.Lock()
    
    async def connect(self) -> None:
        """Establish durable connection with auto-reconnect."""
        async with self._lock:
            if self._connection and not self._connection.is_closed:
                return
            
            try:
                logger.info("[TASK_QUEUE] Connecting to RabbitMQ...")
                self._connection = await aio_pika.connect_robust(
                    self.url,
                    reconnect_interval=5.0,
                    reconnect_attempts=10,
                )
                
                self._channel = await self._connection.channel()
                
                # Declare durable exchange
                self._exchange = await self._channel.declare_exchange(
                    CAMPAIGN_EXCHANGE,
                    type=aio_pika.ExchangeType.DIRECT,
                    durable=True,
                )
                
                # Declare durable queue
                self._queue = await self._channel.declare_queue(
                    CAMPAIGN_QUEUE,
                    durable=True,
                    auto_delete=False,
                )
                
                # Bind queue to exchange
                await self._queue.bind(self._exchange, routing_key=CAMPAIGN_QUEUE)
                
                logger.info("[TASK_QUEUE] Connected to RabbitMQ successfully")
                
            except Exception as e:
                logger.error(f"[TASK_QUEUE] Failed to connect: {e}")
                raise
    
    async def publish(
        self,
        task_id: str,
        payload: Dict[str, Any],
        timeout: float = 1.0,
    ) -> bool:
        """Publish task with 1-second timeout and persistence.
        
        Args:
            task_id: Unique task identifier
            payload: Task parameters (city, festival, etc.)
            timeout: Maximum time to wait for publish (default 1s)
        
        Returns:
            True if published successfully, False on timeout/failure
        """
        try:
            # Ensure connection
            if not self._connection or self._connection.is_closed:
                await asyncio.wait_for(self.connect(), timeout=timeout)
            
            # Prepare persistent message
            message_body = json.dumps({
                "task_id": task_id,
                "payload": payload,
            }).encode()
            
            # Phase 4: Distributed Tracing context injection
            headers = {}
            try:
                from opentelemetry import propagate
                propagate.inject(headers)
                logger.debug(f"[TASK_QUEUE] Injected trace context: {headers}")
            except Exception as otel_err:
                logger.warning(f"[TASK_QUEUE] Failed to inject trace context: {otel_err}")

            message = aio_pika.Message(
                body=message_body,
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,  # Survive restart
                content_type="application/json",
                message_id=task_id,
                headers=headers,
            )
            
            # Publish with timeout
            await asyncio.wait_for(
                self._exchange.publish(
                    message,
                    routing_key=CAMPAIGN_QUEUE,
                ),
                timeout=timeout,
            )
            
            logger.info(f"[TASK_QUEUE] Published task {task_id}")
            return True
            
        except asyncio.TimeoutError:
            logger.warning(f"[TASK_QUEUE] Publish timeout for task {task_id}")
            return False
        except Exception as e:
            logger.error(f"[TASK_QUEUE] Publish failed for task {task_id}: {e}")
            return False
    
    async def close(self) -> None:
        """Graceful shutdown."""
        if self._connection and not self._connection.is_closed:
            await self._connection.close()
            logger.info("[TASK_QUEUE] Connection closed")


# Global singleton instance
task_queue = TaskQueue()

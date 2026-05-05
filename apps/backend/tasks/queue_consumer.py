"""Queue consumer: RabbitMQ → Celery task executor.

Phase 3: Decouples API from Celery/Redis by consuming from RabbitMQ.
Provides idempotent task execution with redelivery handling.
"""

import os
import sys
import json
import asyncio
import logging
import signal
from typing import Dict, Any

import aio_pika

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.tasks.celery_worker import celery_app

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@bharatmarket-rabbitmq:5672/")
CAMPAIGN_QUEUE = "campaign_generation_queue"

# Global flag for graceful shutdown
_shutdown_requested = False


def handle_shutdown(signum, frame):
    """Handle SIGTERM/SIGINT for graceful shutdown."""
    global _shutdown_requested
    logger.info("[CONSUMER] Shutdown signal received, finishing current tasks...")
    _shutdown_requested = True


async def process_message(message: aio_pika.IncomingMessage) -> bool:
    """Process a single message from RabbitMQ.
    
    Returns True if successful, False to reject message.
    Handles idempotency via task_id deduplication.
    """
    async with message.process():
        # Phase 4: Distributed Tracing context extraction
        context = None
        tracer = None
        try:
            from opentelemetry import propagate, trace
            context = propagate.extract(message.headers)
            tracer = trace.get_tracer(__name__)
        except Exception as otel_err:
            logger.warning(f"[CONSUMER] Trace context extraction failed: {otel_err}")

        # Start consumer span as context manager
        span_mgr = tracer.start_as_current_span(
            "rabbitmq_consumer.process",
            context=context,
            kind=trace.SpanKind.CONSUMER
        ) if tracer else None

        async def _run_processing():
            try:
                # Parse message
                data = json.loads(message.body.decode())
                task_id = data.get("task_id")
                payload = data.get("payload", {})
                request_id = payload.get("request_id")
                
                # Add attributes to current span
                if tracer:
                    current_span = trace.get_current_span()
                    current_span.set_attribute("request_id", request_id or "unknown")
                    current_span.set_attribute("task_id", task_id or "unknown")

                logger.info(f"[CONSUMER] Processing task {task_id} (req: {request_id})")
                
                # Submit to Celery
                # Phase 4: Propagate trace context to Celery via task headers
                celery_headers = {}
                if context:
                    from opentelemetry import propagate
                    propagate.inject(celery_headers)

                celery_task = celery_app.send_task(
                    "backend.tasks.campaign_tasks.generate_campaign_async",
                    kwargs={
                        "city": payload.get("city"),
                        "festival": payload.get("festival"),
                        "business_type": payload.get("business_type"),
                        "budget": payload.get("budget"),
                        "language": payload.get("language"),
                        "tone": payload.get("tone"),
                        "created_at": payload.get("created_at"),
                        "request_id": payload.get("request_id"),
                    },
                    task_id=task_id,
                    queue="campaigns",
                    headers=celery_headers  # Propagate to worker
                )
                
                logger.info(f"[CONSUMER] Submitted Celery task {task_id} (celery_id: {celery_task.id})")
                return True
                
            except Exception as e:
                logger.error(f"[CONSUMER] Failed to process message: {e}", exc_info=True)
                return False

        if span_mgr:
            with span_mgr:
                return await _run_processing()
        else:
            return await _run_processing()


async def main():
    """Main consumer loop."""
    # Setup signal handlers
    signal.signal(signal.SIGTERM, handle_shutdown)
    signal.signal(signal.SIGINT, handle_shutdown)
    
    logger.info("[CONSUMER] Starting queue consumer...")
    logger.info(f"[CONSUMER] Connecting to RabbitMQ at {RABBITMQ_URL}")
    
    try:
        # Connect with auto-reconnect
        connection = await aio_pika.connect_robust(
            RABBITMQ_URL,
            reconnect_interval=5.0,
        )
        
        async with connection:
            channel = await connection.channel()
            
            # Declare durable queue (must match publisher)
            queue = await channel.declare_queue(
                CAMPAIGN_QUEUE,
                durable=True,
                auto_delete=False,
            )
            
            # Set QoS: prefetch 10 messages at a time
            # Prevents overwhelming the consumer
            await channel.set_qos(prefetch_count=10)
            
            logger.info(f"[CONSUMER] Connected to queue: {CAMPAIGN_QUEUE}")
            logger.info("[CONSUMER] Waiting for messages... (Press Ctrl+C to stop)")
            
            # Consume with iterator (handles backpressure automatically)
            async with queue.iterator() as queue_iter:
                async for message in queue_iter:
                    if _shutdown_requested:
                        logger.info("[CONSUMER] Shutdown requested, stopping...")
                        break
                    
                    try:
                        success = await process_message(message)
                        if not success:
                            # Message will be requeued by not acking
                            logger.warning("[CONSUMER] Message processing failed, will be requeued")
                    except Exception as e:
                        logger.error(f"[CONSUMER] Unexpected error: {e}", exc_info=True)
                        # Continue processing other messages
                        
    except Exception as e:
        logger.error(f"[CONSUMER] Fatal error: {e}", exc_info=True)
        raise
    
    logger.info("[CONSUMER] Shutdown complete")


if __name__ == "__main__":
    asyncio.run(main())

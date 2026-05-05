"""Celery background worker for heavy campaign generation.

2026 P3 UPGRADE: Multi-queue horizontal scaling architecture.
Supports dedicated workers for different workload types.
"""

import os
from celery import Celery
from celery.signals import task_failure, task_success, task_prerun, task_postrun
import logging

from backend.core.config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# 2026 P3: Redis broker for task queue
redis_url = os.getenv("REDIS_URL", "redis://bharatmarket-redis:6379/0")

celery_app = Celery(
    "bharatmarket",
    broker=redis_url,
    backend=redis_url,
    include=["backend.tasks.campaign_tasks"],
)

# Production-grade Celery configuration with P3 scaling optimizations
celery_app.conf.update(
    # Task execution
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    
    # Worker configuration for horizontal scaling
    # 2026 P4: worker_prefetch_multiplier=1 ensures fair distribution for heavy tasks
    worker_prefetch_multiplier=1,        # Fair task distribution
    worker_max_tasks_per_child=25,       # Prevent memory bloat (reduced from 50)
    worker_disable_rate_limits=False,
    worker_concurrency=10,               # Explicit concurrency limit
    
    # Task timeouts (prevent indefinite hangs)
    task_soft_time_limit=300,            # 5 min soft limit
    task_time_limit=600,                 # 10 min hard limit
    
    # Result backend
    result_expires=3600,                 # 1 hour result expiry
    result_backend=redis_url,
    
    # P3 Multi-queue configuration
    task_default_queue="default",
    task_routes={
        "backend.tasks.campaign_tasks.generate_campaign_async": {
            "queue": "campaigns"
        },
        "backend.tasks.campaign_tasks.validate_campaign_async": {
            "queue": "validation"
        },
        "backend.tasks.campaign_tasks.format_campaign_async": {
            "queue": "formatting"
        },
        "backend.tasks.campaign_tasks.cleanup_old_campaigns": {
            "queue": "maintenance"
        },
        "backend.tasks.campaign_tasks.send_webhook_notification": {
            "queue": "notifications"
        },
    },
    
    # Queue priorities (higher number = higher priority)
    task_inherit_parent_priority=True,
    
    # Reliability
    task_acks_late=True,                 # Ack after completion (reliability)
    task_reject_on_worker_lost=True,     # Requeue if worker dies
    task_track_started=True,
    
    # Dead Letter Queue support via manual routing logic
    # Note: Redis doesn't have native DLQ like RabbitMQ, but we can route failed tasks
    task_send_sent_event=True,
    
    # Connection pooling for Redis
    # Phase 2C FIX: Reduced to 15/30 for minimal connection storm.
    # Aggressive pool reduction prevents thundering-herd reconnect spikes
    # during chaos failover. Connections are lazy-created on demand.
    broker_pool_limit=15,
    redis_max_connections=30,
    
    # P3 Scaling: Worker autoscaler settings
    # Phase 2C FIX: Reduced max_concurrency from 10 to 5.
    # High concurrency caused Redis connection storms during chaos failover.
    worker_autoscaler="celery.worker.autoscale:Autoscaler",
    worker_max_concurrency=5,           # Reduced from 10
    worker_min_concurrency=2,            # Min tasks per worker
)

# Phase 2C FIX: Use sync Redis client for signals to avoid event loop overhead
_sync_redis_client = None

def get_sync_redis():
    global _sync_redis_client
    if _sync_redis_client is None:
        import redis
        _sync_redis_client = redis.Redis.from_url(redis_url, decode_responses=True)
    return _sync_redis_client

@task_prerun.connect
def log_task_start(sender=None, task_id=None, task=None, args=None, kwargs=None, **kwds):
    """Log task start for observability."""
    queue = getattr(sender, "queue", "default")
    logger.info(f"Task {task_id} ({task.name}) started on queue: {queue}")
    
    # Update queue metrics using sync client
    try:
        r = get_sync_redis()
        r.incr(f"metrics:{queue}:processed")
    except Exception as e:
        logger.warning(f"Failed to update queue metrics (sync): {e}")


@task_postrun.connect
def log_task_complete(sender=None, task_id=None, task=None, args=None, kwargs=None, retval=None, state=None, **kwds):
    """Log task completion for observability."""
    if state == "SUCCESS":
        logger.info(f"Task {task_id} ({task.name}) completed successfully")
    else:
        logger.warning(f"Task {task_id} ({task.name}) completed with state: {state}")


@task_failure.connect
def handle_task_failure(sender=None, task_id=None, exception=None, args=None, kwargs=None, **kwds):
    """Log task failures for monitoring and push to DLQ."""
    logger.error(f"Task {task_id} failed: {exception}")
    
    # Update failure metrics and push to DLQ using sync client
    try:
        import json
        import time
        queue = getattr(sender, "queue", "unknown")
        r = get_sync_redis()
        
        # Atomic update
        pipe = r.pipeline()
        pipe.incr(f"metrics:{queue}:failed")
        
        payload = {
            "task_id": task_id,
            "queue": queue,
            "exception": str(exception),
            "args": args,
            "kwargs": kwargs,
            "failed_at": time.time()
        }
        pipe.lpush(f"dlq:{queue}", json.dumps(payload))
        pipe.execute()
        
        logger.info(f"Task {task_id} moved to DLQ (dlq:{queue})")
    except Exception as e:
        logger.warning(f"Failed to process task failure for {task_id}: {e}")


@task_success.connect  
def handle_task_success(sender=None, task_id=None, result=None, **kwargs):
    """Log task success for monitoring."""
    logger.info(f"Task {task_id} completed successfully")


# P3: Worker health monitoring
def get_worker_stats() -> dict:
    """Get current worker statistics for monitoring."""
    try:
        inspect = celery_app.control.inspect()
        stats = inspect.stats()
        active = inspect.active()
        
        return {
            "workers": list(stats.keys()) if stats else [],
            "total_workers": len(stats) if stats else 0,
            "active_tasks": sum(len(tasks) for tasks in active.values()) if active else 0,
            "worker_stats": stats or {},
        }
    except Exception as e:
        logger.error(f"Failed to get worker stats: {e}")
        return {"workers": [], "total_workers": 0, "active_tasks": 0}


if __name__ == "__main__":
    celery_app.start()

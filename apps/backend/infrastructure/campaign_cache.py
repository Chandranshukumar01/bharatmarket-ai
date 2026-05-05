"""Campaign caching layer for P3 scaling architecture.

Re-exports resilient cache classes with circuit breaker, timeout, and DB fallback.
All consumers of CampaignCache / TaskMetadataStore now get automatic resilience.
"""

import json
import logging
from typing import Any, Optional, Dict, List
from .redis_client import get_redis_client

# Phase 2C FIX: Re-export resilient versions for backward compatibility.
# This ensures Celery workers (campaign_tasks.py) and all other callers
# automatically use circuit breaker + DB fallback during Redis chaos.
from backend.infrastructure.resilient_cache import (
    ResilientCampaignCache as CampaignCache,
    ResilientTaskMetadataStore as TaskMetadataStore,
)

logger = logging.getLogger(__name__)


class QueueMetrics:
    """Monitor queue depth and performance."""
    
    @staticmethod
    async def get_queue_length(queue_name: str) -> int:
        """Get current queue length."""
        try:
            redis_client = get_redis_client()
            if not redis_client:
                return 0
                
            return await redis_client.llen(queue_name)
            
        except Exception as e:
            logger.warning(f"Failed to get queue length for {queue_name}: {e}")
            return 0
    
    @staticmethod
    async def increment_processed_count(queue_name: str) -> int:
        """Increment processed task counter."""
        try:
            redis_client = get_redis_client()
            if not redis_client:
                return 0
                
            return await redis_client.incr(f"metrics:{queue_name}:processed")
            
        except Exception as e:
            logger.warning(f"Failed to increment processed count for {queue_name}: {e}")
            return 0
    
    @staticmethod
    async def increment_failed_count(queue_name: str) -> int:
        """Increment failed task counter."""
        try:
            redis_client = get_redis_client()
            if not redis_client:
                return 0
                
            return await redis_client.incr(f"metrics:{queue_name}:failed")
            
        except Exception as e:
            logger.warning(f"Failed to increment failed count for {queue_name}: {e}")
            return 0
    
    @staticmethod
    async def get_metrics(queue_name: str) -> Dict[str, int]:
        """Get queue metrics."""
        try:
            redis_client = get_redis_client()
            if not redis_client:
                return {"queue_length": 0, "processed": 0, "failed": 0}
                
            queue_length = await redis_client.llen(queue_name)
            processed = await redis_client.get(f"metrics:{queue_name}:processed")
            failed = await redis_client.get(f"metrics:{queue_name}:failed")
            
            return {
                "queue_length": queue_length,
                "processed": int(processed or 0),
                "failed": int(failed or 0),
            }
            
        except Exception as e:
            logger.warning(f"Failed to get metrics for {queue_name}: {e}")
            return {"queue_length": 0, "processed": 0, "failed": 0}


class DeadLetterStore:
    """Store failed tasks for manual review and retry."""
    
    @staticmethod
    async def push_to_dlq(queue_name: str, task_id: str, exception: str, args: Any, kwargs: Any) -> int:
        """Push failed task info to a dead-letter queue."""
        try:
            redis_client = get_redis_client()
            if not redis_client:
                return 0
                
            payload = {
                "task_id": task_id,
                "queue": queue_name,
                "exception": str(exception),
                "args": args,
                "kwargs": kwargs,
                "failed_at": __import__("time").time()
            }
            
            return await redis_client.lpush(f"dlq:{queue_name}", json.dumps(payload))
            
        except Exception as e:
            logger.warning(f"Failed to push to DLQ for {task_id}: {e}")
            return 0

    @staticmethod
    async def get_failed_tasks(queue_name: str, count: int = 100) -> List[Dict[str, Any]]:
        """Retrieve failed tasks from DLQ."""
        try:
            redis_client = get_redis_client()
            if not redis_client:
                return []
                
            tasks = await redis_client.lrange(f"dlq:{queue_name}", 0, count - 1)
            return [json.loads(t) for t in tasks]
            
        except Exception as e:
            logger.warning(f"Failed to get failed tasks for {queue_name}: {e}")
            return []


class CacheWarmer:
    """Pre-warm cache with common campaign combinations."""
    
    @staticmethod
    async def warm_common_campaigns() -> int:
        """Pre-generate and cache common campaign combinations."""
        common_combinations = [
            # Major festivals + cities + business types
            {"city": "mumbai", "festival": "diwali_2024", "business_type": "jewelry", "budget": 25000},
            {"city": "delhi", "festival": "diwali_2024", "business_type": "electronics", "budget": 50000},
            {"city": "bangalore", "festival": "pongal", "business_type": "restaurants", "budget": 15000},
            {"city": "jaipur", "festival": "teej", "business_type": "clothing", "budget": 20000},
        ]
        
        warmed_count = 0
        from backend.tasks.campaign_tasks import generate_campaign_async
        
        for combo in common_combinations:
            cache_key = CampaignCache.get_cache_key(
                combo["city"], combo["festival"], combo["business_type"], 
                combo["budget"], ["hindi", "english"]
            )
            
            # Check if already cached
            existing = await CampaignCache.get(cache_key)
            if existing:
                continue
            
            # Submit async task for cache warming
            try:
                generate_campaign_async.delay(
                    city=combo["city"],
                    festival=combo["festival"],
                    business_type=combo["business_type"],
                    budget=combo["budget"],
                    language="hindi",
                    tone="balanced"
                )
                warmed_count += 1
            except Exception as e:
                logger.warning(f"Failed to warm cache for {combo}: {e}")
        
        logger.info(f"Cache warming initiated for {warmed_count} campaigns")
        return warmed_count

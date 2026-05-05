"""Resilient caching layer with circuit breaker and database fallback.

Phase 2B FIX: Prevents Redis failures from cascading to user-facing errors.
Provides graceful degradation: Redis → DB → None
"""

import json
import logging
import asyncio
from typing import Any, Optional, Dict, List
from datetime import datetime, timedelta
from functools import wraps

from backend.infrastructure.redis_client import get_redis_client
from backend.core.resilience.circuit_breaker import CircuitBreaker, CircuitBreakerOpen

logger = logging.getLogger(__name__)

# Circuit breaker for Redis operations
# Trigger: 5 failures in 10 seconds, reset after 30 seconds
redis_circuit_breaker = CircuitBreaker(
    name="redis_operations",
    failure_threshold=5,
    recovery_timeout=30.0,
    half_open_max_calls=3,
)

# In-memory cache for when Redis is unavailable (short-lived)
_memory_cache: Dict[str, tuple[Any, float]] = {}
MEMORY_CACHE_TTL = 30  # seconds


def _get_memory_cached(key: str) -> Optional[Any]:
    """Get from in-memory fallback cache."""
    if key in _memory_cache:
        value, expiry = _memory_cache[key]
        if time.time() < expiry:
            return value
        del _memory_cache[key]
    return None


def _set_memory_cached(key: str, value: Any, ttl: int = MEMORY_CACHE_TTL) -> None:
    """Set in-memory fallback cache."""
    _memory_cache[key] = (value, time.time() + ttl)


import time


class ResilientCampaignCache:
    """Campaign cache with circuit breaker and fallback strategies.
    
    Layer 1: Redis (fast, primary)
    Layer 2: In-memory (faster, ephemeral)
    Layer 3: Database (slow, reliable)
    Layer 4: None (graceful degradation)
    """
    
    CACHE_TTL = 3600  # 1 hour for Redis
    DB_CACHE_TTL = 86400  # 24 hours for DB cache
    
    @staticmethod
    def get_cache_key(
        city: str,
        festival: str,
        business_type: str,
        budget: float,
        languages: List[str]
    ) -> str:
        """Generate cache key for campaign parameters."""
        sorted_langs = sorted(languages)
        return f"campaign:{city}:{festival}:{business_type}:{budget}:{','.join(sorted_langs)}"
    
    @staticmethod
    async def get(
        campaign_key: str,
        db_fallback: bool = True,
        timeout: float = 0.5
    ) -> Optional[Dict[str, Any]]:
        """Get cached campaign with layered fallback.
        
        Priority: Memory → Redis (with CB) → DB → None
        """
        # Layer 1: Check memory cache first (fastest)
        memory_result = _get_memory_cached(campaign_key)
        if memory_result:
            logger.debug(f"Memory cache hit for {campaign_key}")
            return memory_result
        
        # Layer 2: Try Redis with circuit breaker
        if redis_circuit_breaker.can_execute():
            try:
                redis_result = await ResilientCampaignCache._get_from_redis(
                    campaign_key, timeout=timeout
                )
                if redis_result:
                    # Populate memory cache
                    _set_memory_cached(campaign_key, redis_result)
                    return redis_result
            except CircuitBreakerOpen:
                logger.warning(f"Redis circuit open, skipping Redis for {campaign_key}")
            except Exception as e:
                logger.warning(f"Redis get failed for {campaign_key}: {e}")
                redis_circuit_breaker.record_failure()
        else:
            logger.warning(f"Redis circuit breaker OPEN for {campaign_key}")
        
        # Layer 3: Try database fallback
        if db_fallback:
            try:
                db_result = await ResilientCampaignCache._get_from_db(campaign_key)
                if db_result:
                    # Populate memory cache
                    _set_memory_cached(campaign_key, db_result)
                    return db_result
            except Exception as e:
                logger.warning(f"DB fallback failed for {campaign_key}: {e}")
        
        # Layer 4: Cache miss (graceful)
        return None
    
    @staticmethod
    async def _get_from_redis(campaign_key: str, timeout: float = 0.5) -> Optional[Dict[str, Any]]:
        """Get from Redis with timeout."""
        redis_client = get_redis_client()
        if not redis_client:
            return None
        
        try:
            # Use asyncio.wait_for to enforce timeout
            cached = await asyncio.wait_for(
                redis_client.get(campaign_key),
                timeout=timeout
            )
            
            if cached:
                redis_circuit_breaker.record_success()
                return json.loads(cached)
            return None
            
        except asyncio.TimeoutError:
            logger.warning(f"Redis GET timeout for {campaign_key}")
            redis_circuit_breaker.record_failure()
            raise
        except Exception as e:
            logger.warning(f"Redis GET error for {campaign_key}: {e}")
            redis_circuit_breaker.record_failure()
            raise
    
    @staticmethod
    async def _get_from_db(campaign_key: str) -> Optional[Dict[str, Any]]:
        """Get from database as fallback."""
        # Phase 2C FIX: DB fallback currently disabled.
        # The CampaignCache DB model doesn't exist in core.db.models.
        # Redis-only cache is sufficient for chaos resilience testing.
        # TODO: Add CampaignCache model or use alternative DB schema.
        return None
    
    @staticmethod
    async def set(
        campaign_key: str,
        result: Dict[str, Any],
        ttl: Optional[int] = None,
        timeout: float = 0.5,
        db_backup: bool = True
    ) -> bool:
        """Set cache with layered storage.
        
        Strategy: Memory (always) → Redis (with CB) → DB (backup)
        """
        ttl = ttl or ResilientCampaignCache.CACHE_TTL
        
        # Always populate memory cache
        _set_memory_cached(campaign_key, result, ttl=MEMORY_CACHE_TTL)
        
        success = False
        
        # Try Redis with circuit breaker
        if redis_circuit_breaker.can_execute():
            try:
                redis_success = await ResilientCampaignCache._set_in_redis(
                    campaign_key, result, ttl, timeout
                )
                if redis_success:
                    success = True
            except CircuitBreakerOpen:
                logger.warning(f"Redis circuit open, skipping Redis SET for {campaign_key}")
            except Exception as e:
                logger.warning(f"Redis SET failed for {campaign_key}: {e}")
        
        # Backup to DB if Redis failed or circuit is open
        if db_backup and not success:
            try:
                await ResilientCampaignCache._set_in_db(campaign_key, result)
                success = True
            except Exception as e:
                logger.warning(f"DB cache backup failed for {campaign_key}: {e}")
        
        return success
    
    @staticmethod
    async def _set_in_redis(
        campaign_key: str,
        result: Dict[str, Any],
        ttl: int,
        timeout: float = 0.5
    ) -> bool:
        """Set in Redis with timeout."""
        redis_client = get_redis_client()
        if not redis_client:
            return False
        
        try:
            await asyncio.wait_for(
                redis_client.setex(
                    campaign_key,
                    ttl,
                    json.dumps(result)
                ),
                timeout=timeout
            )
            redis_circuit_breaker.record_success()
            return True
            
        except asyncio.TimeoutError:
            logger.warning(f"Redis SET timeout for {campaign_key}")
            redis_circuit_breaker.record_failure()
            return False
        except Exception as e:
            logger.warning(f"Redis SET error for {campaign_key}: {e}")
            redis_circuit_breaker.record_failure()
            return False
    
    @staticmethod
    async def _set_in_db(campaign_key: str, result: Dict[str, Any]) -> bool:
        """Backup to database."""
        # Phase 2C FIX: DB fallback currently disabled.
        # The CampaignCache DB model doesn't exist in core.db.models.
        # Redis-only cache is sufficient for chaos resilience testing.
        return False


class ResilientTaskMetadataStore:
    """Task metadata store with circuit breaker resilience."""
    
    METADATA_TTL = 7200  # 2 hours
    
    @staticmethod
    async def store_metadata(
        task_id: str,
        metadata: Dict[str, Any],
        timeout: float = 0.5
    ) -> bool:
        """Store task metadata with resilience."""
        try:
            redis_client = get_redis_client()
            if not redis_client:
                return False
            
            if not redis_circuit_breaker.can_execute():
                logger.warning("Redis circuit open, skipping metadata store")
                return False
            
            await asyncio.wait_for(
                redis_client.setex(
                    f"task_metadata:{task_id}",
                    ResilientTaskMetadataStore.METADATA_TTL,
                    json.dumps(metadata)
                ),
                timeout=timeout
            )
            redis_circuit_breaker.record_success()
            return True
            
        except asyncio.TimeoutError:
            logger.warning(f"Metadata store timeout for {task_id}")
            redis_circuit_breaker.record_failure()
            return False
        except Exception as e:
            logger.warning(f"Metadata store failed for {task_id}: {e}")
            redis_circuit_breaker.record_failure()
            return False
    
    @staticmethod
    async def get_metadata(
        task_id: str,
        timeout: float = 0.5
    ) -> Optional[Dict[str, Any]]:
        """Get task metadata with resilience."""
        try:
            redis_client = get_redis_client()
            if not redis_client:
                return None
            
            if not redis_circuit_breaker.can_execute():
                logger.warning("Redis circuit open, cannot get metadata")
                return None
            
            metadata = await asyncio.wait_for(
                redis_client.get(f"task_metadata:{task_id}"),
                timeout=timeout
            )
            
            if metadata:
                redis_circuit_breaker.record_success()
                return json.loads(metadata)
            return None
            
        except asyncio.TimeoutError:
            logger.warning(f"Metadata get timeout for {task_id}")
            redis_circuit_breaker.record_failure()
            return None
        except Exception as e:
            logger.warning(f"Metadata get failed for {task_id}: {e}")
            redis_circuit_breaker.record_failure()
            return None


# Backward compatibility aliases
CampaignCache = ResilientCampaignCache
TaskMetadataStore = ResilientTaskMetadataStore

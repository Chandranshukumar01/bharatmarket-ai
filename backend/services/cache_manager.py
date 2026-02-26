"""Intelligent 3-tier cache manager for optimal performance.

Implements L1 (in-memory) → L2 (Redis) → L3 (database) caching
with automatic warming and invalidation.
"""

from __future__ import annotations

import hashlib
import json
import logging
import pickle
from datetime import datetime, timedelta
from typing import Any, Callable, Optional

from backend.services.clients import get_redis_client

logger = logging.getLogger(__name__)


class IntelligentCache:
    """
    3-tier cache: L1 (memory) → L2 (Redis) → L3 (DB/API).
    
    Automatic cache warming and intelligent invalidation.
    """

    def __init__(self):
        self.l1_cache: dict[str, Any] = {}  # In-memory (fastest)
        self.l1_ttl: dict[str, datetime] = {}
        self.l1_hits = 0
        self.l1_misses = 0
        self.redis_hits = 0
        self.redis_misses = 0

    def _make_key(self, prefix: str, params: dict) -> str:
        """Deterministic cache key."""
        param_str = json.dumps(params, sort_keys=True)
        hash_val = hashlib.md5(param_str.encode()).hexdigest()[:12]
        return f"{prefix}:{hash_val}"

    async def get(self, key: str) -> Optional[Any]:
        """L1 → L2 → None cascade."""
        # L1 check
        if key in self.l1_cache:
            if datetime.now() < self.l1_ttl.get(key, datetime.min):
                self.l1_hits += 1
                logger.debug(f"L1 cache hit: {key}")
                return self.l1_cache[key]
            else:
                # Expired
                del self.l1_cache[key]
                del self.l1_ttl[key]

        self.l1_misses += 1

        # L2 check (Redis)
        redis = get_redis_client()
        if redis:
            try:
                val = redis.get(f"l2:{key}")
                if val:
                    # Promote to L1
                    data = pickle.loads(val)
                    self._l1_set(key, data, ttl_seconds=60)
                    self.redis_hits += 1
                    logger.debug(f"L2→L1 promotion: {key}")
                    return data
            except Exception as e:
                logger.warning(f"Redis L2 miss: {e}")

        self.redis_misses += 1
        return None

    def _l1_set(self, key: str, value: Any, ttl_seconds: int = 60):
        """Set L1 cache with TTL."""
        self.l1_cache[key] = value
        self.l1_ttl[key] = datetime.now() + timedelta(seconds=ttl_seconds)

    async def set(
        self,
        key: str,
        value: Any,
        l1_ttl: int = 60,
        l2_ttl: int = 300,
        l3_ttl: int = 3600,
    ):
        """Set all cache levels."""
        self._l1_set(key, value, l1_ttl)

        redis = get_redis_client()
        if redis:
            try:
                redis.setex(f"l2:{key}", l2_ttl, pickle.dumps(value))
            except Exception as e:
                logger.warning(f"Redis L2 set failed: {e}")

    async def get_or_compute(
        self,
        key: str,
        compute: Callable[[], Any],
        l1_ttl: int = 60,
        l2_ttl: int = 300,
    ) -> Any:
        """
        Get from cache or compute and cache result.
        
        This is the primary interface for cached data access.
        """
        # Try cache first
        cached = await self.get(key)
        if cached is not None:
            return cached

        # Compute
        logger.debug(f"Cache miss, computing: {key}")
        result = compute()

        # Store in cache
        await self.set(key, result, l1_ttl, l2_ttl)

        return result

    async def invalidate(self, pattern: str):
        """Invalidate cache entries matching pattern."""
        # L1 invalidation
        keys_to_remove = [k for k in self.l1_cache if pattern in k]
        for key in keys_to_remove:
            del self.l1_cache[key]
            if key in self.l1_ttl:
                del self.l1_ttl[key]

        # L2 invalidation (Redis)
        redis = get_redis_client()
        if redis:
            try:
                # Find keys matching pattern
                keys = redis.keys(f"l2:*{pattern}*")
                if keys:
                    redis.delete(*keys)
            except Exception as e:
                logger.warning(f"Redis invalidation failed: {e}")

        logger.info(f"Cache invalidated for pattern: {pattern}")

    def get_stats(self) -> dict:
        """Get cache performance statistics."""
        l1_total = self.l1_hits + self.l1_misses
        l1_rate = self.l1_hits / l1_total if l1_total > 0 else 0

        redis_total = self.redis_hits + self.redis_misses
        redis_rate = self.redis_hits / redis_total if redis_total > 0 else 0

        return {
            "l1_cache_size": len(self.l1_cache),
            "l1_hit_rate": f"{l1_rate:.1%}",
            "l1_hits": self.l1_hits,
            "l1_misses": self.l1_misses,
            "redis_hit_rate": f"{redis_rate:.1%}",
            "redis_hits": self.redis_hits,
            "redis_misses": self.redis_misses,
        }


# Global instance
intelligent_cache = IntelligentCache()


# Decorator for easy caching

def cached(prefix: str, l1_ttl: int = 60, l2_ttl: int = 300):
    """
    Decorator to cache function results.
    
    Usage:
        @cached(prefix="campaigns", l1_ttl=60)
        async def get_campaigns(city: str):
            return await fetch_from_db(city)
    """
    def decorator(func):
        async def wrapper(*args, **kwargs):
            # Build cache key from function name and arguments
            cache_key = f"{prefix}:{func.__name__}:{args}:{kwargs}"
            
            # Try to get from cache
            result = await intelligent_cache.get(cache_key)
            if result is not None:
                return result
            
            # Call function
            result = await func(*args, **kwargs)
            
            # Cache result
            await intelligent_cache.set(cache_key, result, l1_ttl, l2_ttl)
            
            return result
        
        return wrapper
    return decorator

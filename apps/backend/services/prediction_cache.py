"""Redis caching layer for festival predictions with semantic similarity (2026).

Provides smart caching with TTL for festival predictions that don't change often.
Implements semantic caching: "Diwali JAIPUR" vs "Diwali in Jaipur" fuzzy matching.
Cache hit: < 2ms, Cache miss: compute and store
"""

import hashlib
import json
import inspect
import logging
import time
from functools import wraps
from typing import Callable, Optional, Dict, Any, cast
from dataclasses import dataclass, field
from datetime import datetime
import anyio

from backend.services.clients import get_redis_client
from backend.services.ai_cache import calculate_semantic_similarity
from backend.utils.async_singleflight import get_prediction_singleflight

logger = logging.getLogger(__name__)


def festival_city_key(festival: str, city: str) -> str:
    """Generate cache key for festival/city combination."""
    return f"prediction:{festival.lower()}:{city.lower()}".replace(" ", "_").strip()


# 2026 Semantic Caching Configuration
SEMANTIC_CACHE_ENABLED = True
SEMANTIC_SIMILARITY_THRESHOLD = 0.90  # 90% similarity for fuzzy match
MAX_SEMANTIC_ENTRIES = 500  # In-memory semantic cache size


@dataclass
class PredictionCacheEntry:
    """Cache entry with semantic similarity support."""

    key: str
    festival: str
    city: str
    result: Any
    timestamp: datetime = field(default_factory=datetime.utcnow)
    access_count: int = 0

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "festival": self.festival,
            "city": self.city,
            "timestamp": self.timestamp.isoformat(),
            "access_count": self.access_count,
        }


def _calculate_festival_similarity(
    festival1: str, city1: str, festival2: str, city2: str
) -> float:
    """Calculate semantic similarity between two festival+city combinations.

    2026 Standard: Fuzzy matching for paraphrased queries like:
    - "Diwali JAIPUR" vs "Diwali in Jaipur" -> 0.95 similarity
    - "Holi Mumbai" vs "Holi celebration Mumbai" -> 0.90 similarity

    Args:
        festival1: First festival name
        city1: First city name
        festival2: Second festival name
        city2: Second city name

    Returns:
        Combined similarity score 0.0-1.0
    """
    # Festival similarity (exact match usually)
    festival_sim = calculate_semantic_similarity(festival1, festival2)

    # City similarity (handles "JAIPUR" vs "Jaipur", "in Jaipur", etc.)
    city_sim = calculate_semantic_similarity(city1, city2)

    # Weighted: 40% festival, 60% city (city has more variation)
    return (0.4 * festival_sim) + (0.6 * city_sim)


class SemanticPredictionCache:
    """Semantic prediction cache with fuzzy matching (2026).

    Implements dual-layer caching:
    1. Exact key match (Redis)
    2. Semantic similarity match (in-memory fuzzy search)
    """

    def __init__(self):
        self._semantic_entries: Dict[str, PredictionCacheEntry] = {}
        self._lock = anyio.Lock()
        self.stats = {
            "exact_hits": 0,
            "semantic_hits": 0,
            "misses": 0,
            "total_lookups": 0,
        }

    def get_stats(self) -> dict:
        """Get semantic cache statistics."""
        total = self.stats["total_lookups"]
        return {
            **self.stats,
            "hit_rate": (self.stats["exact_hits"] + self.stats["semantic_hits"]) / total
            if total > 0
            else 0,
            "semantic_hit_rate": self.stats["semantic_hits"] / total
            if total > 0
            else 0,
            "cache_size": len(self._semantic_entries),
        }

    async def find_semantic_match(
        self, festival: str, city: str, threshold: float = SEMANTIC_SIMILARITY_THRESHOLD
    ) -> Optional[PredictionCacheEntry]:
        """Find semantically similar cached prediction (offloaded to thread)."""
        def _search():
            best_match = None
            best_score = 0.0

            for entry in self._semantic_entries.values():
                score = _calculate_festival_similarity(
                    festival, city, entry.festival, entry.city
                )
                if score > best_score and score >= threshold:
                    best_score = score
                    best_match = entry
            return best_match, best_score

        # 2026 CPU Offloading: Move fuzzy matching loop off the event loop
        best_match, best_score = await anyio.to_thread.run_sync(_search)

        if best_match:
            async with self._lock:
                match = cast(PredictionCacheEntry, best_match)
                match.access_count += 1
            logger.debug(
                f"Semantic cache hit: {festival}/{city} -> {match.festival}/{match.city} ({best_score:.2f})"
            )

        return best_match

    async def store(self, key: str, festival: str, city: str, result: Any):
        """Store prediction in semantic cache (thread-safe)."""
        # Normalize for stored consistency
        f_norm = festival.strip().lower()
        c_norm = city.strip().lower()

        entry = PredictionCacheEntry(
            key=key, festival=f_norm, city=c_norm, result=result
        )

        async with self._lock:
            # Maintain size limit
            if len(self._semantic_entries) >= MAX_SEMANTIC_ENTRIES:
                # Remove least accessed entry
                lru_key = min(
                    self._semantic_entries.keys(),
                    key=lambda k: self._semantic_entries[k].access_count,
                )
                self._semantic_entries.pop(lru_key, None)

            self._semantic_entries[key] = entry

    def clear(self):
        """Clear all semantic cache entries."""
        self._semantic_entries.clear()


# Global semantic prediction cache instance (2026)
semantic_prediction_cache = SemanticPredictionCache()


def cached(
    ttl: int = 3600 * 24,
    key_builder: Optional[Callable] = None,
    prefix: str = "cache",
    semantic_check: bool = True,  # 2026: Enable semantic similarity by default
):  # 24 hours default
    """Decorator to cache function results in Redis with semantic similarity.

    Args:
        ttl: Time to live in seconds
        key_builder: Function to build cache key from arguments
        prefix: Key prefix for namespacing
        semantic_check: Enable fuzzy semantic matching (2026)
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            redis = get_redis_client()

            # Build cache key
            if key_builder:
                cache_key = key_builder(*args, **kwargs)
            else:
                # 2026 FIX: Deterministic key builder using hashlib
                # Previous: str(arg) on objects produced unstable keys
                key_parts = [prefix, func.__name__]
                hash_input_parts = []
                for arg in args:
                    s = str(arg).lower().replace(" ", "_")
                    key_parts.append(s[:32])  # Readable prefix
                    hash_input_parts.append(s)
                for k, v in sorted(kwargs.items()):
                    s = f"{k}:{str(v).lower().replace(' ', '_')}"
                    hash_input_parts.append(s)
                # Add hash suffix for collision resistance
                if hash_input_parts:
                    h = hashlib.md5(
                        "|".join(hash_input_parts).encode(),
                        usedforsecurity=False,
                    ).hexdigest()[:12]
                    key_parts.append(h)
                cache_key = ":".join(key_parts)

            # Try to get from cache
            if redis:
                try:
                    start = time.time()
                    cached_value = await redis.get(cache_key)
                    cache_time = (time.time() - start) * 1000

                    if cached_value:
                        logger.info(f"[METRIC] redis_hit=1 key={cache_key}")
                        semantic_prediction_cache.stats["exact_hits"] += 1
                        semantic_prediction_cache.stats["total_lookups"] += 1
                        return {
                            "result": json.loads(cached_value),
                            "cached": True,
                            "cache_time_ms": round(float(cache_time), 2),
                            "match_type": "exact",
                        }
                except Exception as e:
                    logger.debug(f"Cache read error: {e}")

            # 2026: Semantic similarity check for festival predictions
            semantic_canonical_key = None
            if semantic_check and len(args) >= 2:
                festival = str(args[0]).strip().lower()
                city = str(args[1]).strip().lower()

                semantic_match = await semantic_prediction_cache.find_semantic_match(
                    festival, city
                )
                if semantic_match:
                    semantic_prediction_cache.stats["semantic_hits"] += 1
                    semantic_prediction_cache.stats["total_lookups"] += 1
                    return {
                        "result": semantic_match.result,
                        "cached": True,
                        "cache_time_ms": 0.5,
                        "match_type": "semantic",
                    }

                # Robust Canonicalization: Remove EVERYTHING except alphanumeric
                def clean_text(t: str) -> str:
                    import re

                    t = t.lower()
                    for word in ["in", "the", "at", "for", "a", "of", "and"]:
                        t = re.sub(rf"\b{word}\b", "", t)
                    clean = re.sub(r"[^a-z0-9]", "", t)
                    return clean[:24]

                f_can = clean_text(festival)
                c_can = clean_text(city)
                semantic_canonical_key = f"{prefix}:sf_sem:{f_can}:{c_can}"

            semantic_prediction_cache.stats["misses"] += 1
            semantic_prediction_cache.stats["total_lookups"] += 1
            logger.info(f"[METRIC] redis_hit=0 key={cache_key}")

            # 2026: Use singleflight to prevent cache stampede
            singleflight_key = semantic_canonical_key or cache_key
            singleflight = get_prediction_singleflight()

            async def compute_and_cache():
                """Compute result and store in cache - executed only once per key."""
                result = await func(*args, **kwargs)

                # Store in Redis if available
                if redis and result:
                    try:
                        await redis.setex(cache_key, ttl, json.dumps(result, default=str))
                    except Exception as e:
                        logger.error(f"Redis write error: {e}", exc_info=True)

                # Store in semantic cache (Independent of Redis)
                if result and semantic_check and len(args) >= 2:
                    try:
                        f_val = str(args[0]).strip().lower()
                        c_val = str(args[1]).strip().lower()
                        await semantic_prediction_cache.store(
                            cache_key, f_val, c_val, result
                        )
                    except Exception as e:
                        logger.debug(f"Semantic cache store error: {e}")

                return result

            # Execute with singleflight coalescing
            result = await singleflight.do(singleflight_key, compute_and_cache)

            return {
                "result": result,
                "cached": False,
                "cache_time_ms": None,
                "match_type": "miss",
            }

        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            redis = get_redis_client()

            # Build cache key
            if key_builder:
                cache_key = key_builder(*args, **kwargs)
            else:
                # 2026 FIX: Deterministic key builder (sync mirror of async)
                key_parts = [prefix, func.__name__]
                hash_input_parts = []
                for arg in args:
                    s = str(arg).lower().replace(" ", "_")
                    key_parts.append(s[:32])
                    hash_input_parts.append(s)
                for k, v in sorted(kwargs.items()):
                    s = f"{k}:{str(v).lower().replace(' ', '_')}"
                    hash_input_parts.append(s)
                if hash_input_parts:
                    h = hashlib.md5(
                        "|".join(hash_input_parts).encode(),
                        usedforsecurity=False,
                    ).hexdigest()[:12]
                    key_parts.append(h)
                cache_key = ":".join(key_parts)

            # Try to get from cache
            if redis:
                try:
                    start = time.time()
                    import asyncio
                    try:
                        loop = asyncio.get_running_loop()
                        cached_value = None # Cannot block synchronously in running loop, skip L2 cache
                    except RuntimeError:
                        cached_value = asyncio.run(redis.get(cache_key))
                    cache_time = (time.time() - start) * 1000

                    if cached_value:
                        return {
                            "result": json.loads(cached_value),
                            "cached": True,
                            "cache_time_ms": round(cache_time, 2),
                        }
                except Exception as e:
                    logger.debug(f"Cache read error: {e}")

            # Compute result
            result = func(*args, **kwargs)

            # Store in cache
            if redis and result:
                try:
                    import asyncio
                    try:
                        loop = asyncio.get_running_loop()
                        loop.create_task(redis.setex(cache_key, ttl, json.dumps(result, default=str)))
                    except RuntimeError:
                        asyncio.run(redis.setex(cache_key, ttl, json.dumps(result, default=str)))
                except Exception as e:
                    logger.error(f"Cache write error: {e}", exc_info=True)

            return {
                "result": result,
                "cached": False,
                "cache_time_ms": None,
            }

        # Return appropriate wrapper based on if func is async
        if inspect.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    return decorator


class PredictionCache:
    """Cache manager for festival predictions."""

    def __init__(self):
        self.redis = get_redis_client()

    async def get_prediction(self, festival: str, city: str) -> Optional[dict]:
        """Get cached prediction for festival/city."""
        if not self.redis:
            return None

        key = festival_city_key(festival, city)
        try:
            data = await self.redis.get(key)
            if data:
                logger.info(f"[METRIC] redis_hit=1 key={key}")
                return json.loads(data)
            else:
                logger.info(f"[METRIC] redis_hit=0 key={key}")
        except Exception as e:
            logger.error(f"Cache get error: {e}")

        return None

    async def set_prediction(
        self, festival: str, city: str, prediction: dict, ttl: int = 3600 * 24
    ) -> bool:
        """Cache prediction for festival/city."""
        if not self.redis:
            return False

        key = festival_city_key(festival, city)
        try:
            await self.redis.setex(key, ttl, json.dumps(prediction, default=str))
            return True
        except Exception as e:
            logger.error(f"Cache set error: {e}")
            return False

    async def invalidate_prediction(self, festival: str, city: str) -> bool:
        """Invalidate cached prediction."""
        if not self.redis:
            return False

        key = festival_city_key(festival, city)
        try:
            self.redis.delete(key)
            return True
        except Exception as e:
            logger.error(f"Cache invalidate error: {e}")
            return False

    def get_cache_stats(self) -> dict:
        """Get cache statistics."""
        if not self.redis:
            return {"available": False}

        try:
            info = self.redis.info()
            return {
                "available": True,
                "used_memory_human": info.get("used_memory_human"),
                "connected_clients": info.get("connected_clients"),
                "hit_rate": info.get("keyspace_hits", 0)
                / max(1, info.get("keyspace_hits", 0) + info.get("keyspace_misses", 0)),
            }
        except Exception as e:
            return {"available": False, "error": str(e)}


# Global cache instance
_prediction_cache: Optional[PredictionCache] = None


def get_prediction_cache() -> PredictionCache:
    """Get or create prediction cache singleton."""
    global _prediction_cache
    if _prediction_cache is None:
        _prediction_cache = PredictionCache()
    return _prediction_cache


# Convenience decorator for festival predictions


def cache_prediction(ttl: int = 3600 * 24):
    """Decorator to cache festival predictions."""
    return cached(
        ttl=ttl,
        key_builder=lambda festival, city, *args, **kwargs: festival_city_key(
            festival, city
        ),
        prefix="prediction",
    )

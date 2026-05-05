"""Redis caching layer for festival predictions with semantic similarity (2026).

Provides smart caching with TTL for festival predictions that don't change often.
Implements semantic caching: "Diwali JAIPUR" vs "Diwali in Jaipur" fuzzy matching.

Features:
  - L2 Redis exact match
  - L1 semantic in-memory fuzzy match
  - Stale-while-revalidate for zero-latency cache refreshes
  - Circuit breaker for Redis unavailability
  - Singleflight to prevent cache stampede
"""

import asyncio
import inspect
import json
import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from functools import wraps
from typing import Any

import anyio
import redis.exceptions as redis_exceptions

from ...utils.async_singleflight import get_prediction_singleflight
from ..clients import get_redis_client
from .ai import calculate_semantic_similarity

logger = logging.getLogger(__name__)


def festival_city_key(festival: str, city: str) -> str:
    """Generate cache key for festival/city combination."""
    festival_clean = festival.strip().lower().replace(" ", "_")
    city_clean = city.strip().lower().replace(" ", "_")
    return f"prediction:{festival_clean}:{city_clean}"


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


def _calculate_festival_similarity(festival1: str, city1: str, festival2: str, city2: str) -> float:
    """Calculate semantic similarity between two festival+city combinations.

    2026 Standard: Fuzzy matching for paraphrased queries like:
    - "Diwali JAIPUR" vs "Diwali in Jaipur" -> 0.95 similarity
    - "Holi Mumbai" vs "Holi celebration Mumbai" -> 0.90 similarity
    """
    festival_sim = calculate_semantic_similarity(festival1, festival2)
    city_sim = calculate_semantic_similarity(city1, city2)
    return (0.4 * festival_sim) + (0.6 * city_sim)


def _canonicalize(text: str) -> str:
    """Robust text canonicalization — remove stopwords and non-alphanum."""
    t = text.lower()
    for w in ("in", "the", "at", "for", "a", "of", "and"):
        t = re.sub(rf"\b{w}\b", "", t)
    return re.sub(r"[^a-z0-9]", "", t)[:10]


class SemanticPredictionCache:
    """Semantic prediction cache with O(1) canonical hash lookup (2026).

    Implements dual-layer caching:
    1. Exact key match (Redis)
    2. Semantic similarity match (O(1) canonical hashed buckets)
    """

    def __init__(self):
        self._semantic_entries: dict[str, PredictionCacheEntry] = {}
        self._canonical_map: dict[str, str] = {}  # canonical_key -> cache_key
        self._lock = anyio.Lock()
        self.stats = {
            "exact_hits": 0,
            "semantic_hits": 0,
            "stale_hits": 0,
            "misses": 0,
            "total_lookups": 0,
        }

    def get_stats(self) -> dict:
        """Get semantic cache statistics."""
        total = self.stats["total_lookups"]
        return {
            **self.stats,
            "hit_rate": (
                self.stats["exact_hits"] + self.stats["semantic_hits"] + self.stats["stale_hits"]
            )
            / total
            if total > 0
            else 0,
            "semantic_hit_rate": self.stats["semantic_hits"] / total if total > 0 else 0,
            "cache_size": len(self._semantic_entries),
        }

    async def find_semantic_match(
        self,
        festival: str,
        city: str,
        threshold: float = SEMANTIC_SIMILARITY_THRESHOLD,
        cpu_pool=None,
    ) -> PredictionCacheEntry | None:
        """Find semantically similar cached prediction via O(1) canonical bucket lookup.

        Replaces O(n) fuzzy matching loop with instant hash map lookup.
        """
        canon_key = f"{_canonicalize(festival)}:{_canonicalize(city)}"

        async with self._lock:
            # O(1) Fast Path: canonical key match
            real_key = self._canonical_map.get(canon_key)
            if real_key and real_key in self._semantic_entries:
                match = self._semantic_entries[real_key]
                match.access_count += 1
                return match

        return None

    async def store(self, key: str, festival: str, city: str, result: Any):
        """Store prediction in semantic cache (thread-safe, LFU eviction)."""
        f_norm = festival.strip().lower()
        c_norm = city.strip().lower()
        canon_key = f"{_canonicalize(f_norm)}:{_canonicalize(c_norm)}"

        entry = PredictionCacheEntry(key=key, festival=f_norm, city=c_norm, result=result)

        async with self._lock:
            if len(self._semantic_entries) >= MAX_SEMANTIC_ENTRIES:
                # LFU (Least Frequently Used) eviction
                lfu_key = min(
                    self._semantic_entries.keys(),
                    key=lambda k: self._semantic_entries[k].access_count,
                )
                evicted = self._semantic_entries.pop(lfu_key, None)
                if evicted:
                    evicted_canon = (
                        f"{_canonicalize(evicted.festival)}:{_canonicalize(evicted.city)}"
                    )
                    if self._canonical_map.get(evicted_canon) == lfu_key:
                        self._canonical_map.pop(evicted_canon, None)

            self._semantic_entries[key] = entry
            self._canonical_map[canon_key] = key

    def clear(self):
        """Clear all semantic cache entries."""
        self._semantic_entries.clear()
        self._canonical_map.clear()


# Global semantic prediction cache instance (2026)
semantic_prediction_cache = SemanticPredictionCache()

# Global state for Redis circuit breaker
_redis_available = True
_last_redis_check = 0.0


def _extract_festival_city(args, kwargs):
    """Extract festival and city from function arguments.

    Supports: direct kwargs, positional args (city, festival, ...),
    Pydantic model, dict, and request-object patterns.
    """
    festival = kwargs.get("festival")
    city = kwargs.get("city")

    if festival and city:
        return str(festival), str(city)

    # Positional args: orchestrator signature is (city, festival, ...)
    if len(args) >= 2:
        return str(args[1]), str(args[0])
    elif args:
        target = args[0]
        if hasattr(target, "festival") and hasattr(target, "city"):
            return str(target.festival), str(target.city)
        elif isinstance(target, dict):
            f = target.get("festival")
            c = target.get("city")
            if f and c:
                return str(f), str(c)

    # Search all kwargs for request-like objects
    for v in kwargs.values():
        if hasattr(v, "festival") and hasattr(v, "city"):
            return str(v.festival), str(v.city)

    return None, None


def cached(
    ttl: int = 3600 * 24,
    key_builder: Callable | None = None,
    prefix: str = "cache",
    semantic_check: bool = True,
):
    """Decorator to cache function results with stale-while-revalidate.

    Cache lookup order:
      1. L2 Redis exact match
      2. L1 Semantic in-memory fuzzy match
      3. Stale-while-revalidate (serve old result, refresh in background)
      4. Singleflight compute (only one inflight computation per key)

    Args:
        ttl: Time to live in seconds (default 24h)
        key_builder: Optional function to build cache key from arguments
        prefix: Key prefix for namespacing
        semantic_check: Enable fuzzy semantic matching
    """

    def decorator(func: Callable) -> Callable:
        # Per-function stale store and in-flight refresh tracker
        _stale_store: dict[str, Any] = {}
        _background_refresh: set = set()

        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            global _redis_available, _last_redis_check
            redis = get_redis_client()

            # ── Build cache key ──────────────────────────────────
            if key_builder:
                cache_key = key_builder(*args, **kwargs)
            else:
                key_parts = [prefix, func.__name__]
                for k, v in sorted(kwargs.items()):
                    if k == "historical_series":
                        key_parts.append(
                            "historical_series:present" if v else "historical_series:none"
                        )
                    else:
                        key_parts.append(f"{k}:{str(v).lower().replace(' ', '_')}")
                cache_key = ":".join(key_parts)

            # ── Circuit breaker ──────────────────────────────────
            if not _redis_available and time.time() - _last_redis_check < 30:
                redis = None

            try:
                # ── L2: Redis exact match ────────────────────────
                if redis:
                    try:
                        start = time.time()
                        cached_value = await asyncio.wait_for(redis.get(cache_key), timeout=0.5)
                        cache_time = (time.time() - start) * 1000

                        if cached_value:
                            logger.info(
                                f"[METRIC] redis_hit=1 key={cache_key} latency_ms={cache_time:.2f}"
                            )
                            semantic_prediction_cache.stats["exact_hits"] += 1
                            semantic_prediction_cache.stats["total_lookups"] += 1
                            parsed = json.loads(cached_value)
                            _stale_store[cache_key] = parsed
                            return {
                                "result": parsed,
                                "cached": True,
                                "cache_time_ms": round(float(cache_time), 2),
                                "match_type": "exact",
                            }
                        logger.debug(f"[METRIC] redis_miss key={cache_key}")
                    except (redis_exceptions.RedisError, TimeoutError) as e:
                        _redis_available = False
                        _last_redis_check = time.time()
                        logger.warning(f"Redis unavailable, tripping circuit breaker: {e}")
                    except Exception as e:
                        logger.exception(f"Cache read failure: {e}")

                # ── Extract festival/city ────────────────────────
                festival, city = _extract_festival_city(args, kwargs)
                f_norm = festival.strip().lower() if festival else None
                c_norm = city.strip().lower() if city else None

                # ── L1: Semantic in-memory match ─────────────────
                if semantic_check and f_norm and c_norm:
                    cpu_pool = None
                    for arg in args:
                        if hasattr(arg, "app"):
                            cpu_pool = getattr(arg.app.state, "cpu_pool", None)
                            break

                    semantic_match = await semantic_prediction_cache.find_semantic_match(
                        f_norm, c_norm, cpu_pool=cpu_pool
                    )
                    if semantic_match:
                        semantic_prediction_cache.stats["semantic_hits"] += 1
                        semantic_prediction_cache.stats["total_lookups"] += 1
                        logger.info(f"[CACHE] Semantic hit for {f_norm}/{c_norm}")
                        _stale_store[cache_key] = semantic_match.result
                        return {
                            "result": semantic_match.result,
                            "cached": True,
                            "cache_time_ms": 0.5,
                            "match_type": "semantic",
                        }

                # ── Stale-While-Revalidate ───────────────────────
                stale_result = _stale_store.get(cache_key)
                if stale_result and cache_key not in _background_refresh:
                    logger.info(f"[CACHE] Serving stale-while-revalidate for {cache_key}")

                    async def _bg_recompute(_ck=cache_key, _fn=f_norm, _cn=c_norm):
                        try:
                            _background_refresh.add(_ck)
                            new_result = await func(*args, **kwargs)
                            _stale_store[_ck] = new_result
                            if redis:
                                try:
                                    await redis.setex(_ck, ttl, json.dumps(new_result, default=str))
                                except Exception:
                                    pass
                            if semantic_check and _fn and _cn:
                                await semantic_prediction_cache.store(_ck, _fn, _cn, new_result)
                            logger.info(f"[CACHE] Background revalidation complete for {_ck}")
                        except Exception as exc:
                            logger.warning(f"[CACHE] Background revalidation failed: {exc}")
                        finally:
                            _background_refresh.discard(_ck)

                    task = asyncio.create_task(_bg_recompute(), name=f"swr:{cache_key[:50]}")
                    task.add_done_callback(lambda t: None)

                    semantic_prediction_cache.stats["stale_hits"] += 1
                    semantic_prediction_cache.stats["total_lookups"] += 1
                    return {
                        "result": stale_result,
                        "cached": True,
                        "cache_time_ms": 0.0,
                        "match_type": "stale",
                    }

                # ── Cache miss: compute with singleflight ────────
                semantic_prediction_cache.stats["misses"] += 1
                semantic_prediction_cache.stats["total_lookups"] += 1

                if f_norm and c_norm:
                    sf_key = f"{prefix}:sf_sem:{_canonicalize(f_norm)}:{_canonicalize(c_norm)}"
                else:
                    sf_key = cache_key

                singleflight = get_prediction_singleflight()

                async def compute_and_cache():
                    """Compute result and store in all cache tiers."""
                    compute_start = time.time()
                    result = await func(*args, **kwargs)
                    compute_ms = (time.time() - compute_start) * 1000
                    logger.info(f"[METRIC] recompute_ms={compute_ms:.1f} key={cache_key}")

                    if result:
                        _stale_store[cache_key] = result
                        if redis:
                            try:
                                await redis.setex(cache_key, ttl, json.dumps(result, default=str))
                            except Exception as e:
                                logger.warning(f"Redis write failure: {e}")
                        if semantic_check and f_norm and c_norm:
                            try:
                                await semantic_prediction_cache.store(
                                    cache_key, f_norm, c_norm, result
                                )
                            except Exception as e:
                                logger.warning(f"Semantic cache store failure: {e}")

                    return result

                result = await singleflight.do(sf_key, compute_and_cache)
                return {
                    "result": result,
                    "cached": False,
                    "cache_time_ms": None,
                    "match_type": "miss",
                }
            except Exception as e:
                logger.exception(f"CACHING CRITICAL FAILURE: {e}")
                result = await func(*args, **kwargs)
                return {
                    "result": result,
                    "cached": False,
                    "cache_time_ms": None,
                    "match_type": "miss",
                }

        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            """Synchronous fallback wrapper (rarely used)."""
            result = func(*args, **kwargs)
            return {
                "result": result,
                "cached": False,
                "cache_time_ms": None,
            }

        if inspect.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    return decorator


class PredictionCache:
    """Cache manager for festival predictions."""

    def __init__(self):
        self.redis = get_redis_client()

    async def get_prediction(self, festival: str, city: str) -> dict | None:
        """Get cached prediction for festival/city."""
        if not self.redis:
            return None

        key = festival_city_key(festival, city)
        try:
            data = await self.redis.get(key)
            if data:
                logger.info(f"[METRIC] redis_hit=1 key={key}")
                return json.loads(data)
            logger.debug(f"[METRIC] redis_miss key={key}")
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
            await self.redis.delete(key)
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
_prediction_cache: PredictionCache | None = None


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
        key_builder=lambda festival, city, *args, **kwargs: festival_city_key(festival, city),
        prefix="prediction",
    )

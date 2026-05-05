"""Intelligent 3-tier cache manager for optimal performance.

Implements L1 (in-memory) → L2 (Redis) → L3 (SQLite disk) caching
with automatic promotion and intelligent invalidation.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import sqlite3
import time
from datetime import datetime, timedelta
from pathlib import Path
import inspect
from functools import wraps
from typing import Any, Callable, Optional

from backend.services.clients import get_redis_client

logger = logging.getLogger(__name__)

# 2026 VALIDATION: L3 Cache Bypass Toggle for Root Cause Analysis
# Set DISABLE_L3_CACHE=1 to bypass SQLite L3 and prove blocking is the cause
DISABLE_L3_CACHE = os.environ.get("DISABLE_L3_CACHE", "0") == "1"
if DISABLE_L3_CACHE:
    logger.warning("VALIDATION MODE: L3 cache DISABLED - SQLite blocking test active")


class IntelligentCache:
    """
    3-tier cache: L1 (memory) → L2 (Redis) → L3 (SQLite disk).

    Automatic cache warming, intelligent invalidation, and tier promotion.

    Architecture:
    - L1: In-memory Python dict (fastest, 60s TTL default)
    - L2: Redis (distributed, 5min TTL default)
    - L3: SQLite disk (persistent, 1hr+ TTL default)
    """

    def __init__(self, l3_path: Optional[str] = None, lazy_init: bool = True):
        self.l1_cache: dict[str, Any] = {}  # In-memory (fastest)
        self.l1_ttl: dict[str, datetime] = {}
        self.l1_hits = 0
        self.l1_misses = 0
        self.redis_hits = 0
        self.redis_misses = 0
        self.l3_hits = 0
        self.l3_misses = 0
        self._l3_initialized = False

        # L3: SQLite disk cache
        if l3_path is None:
            # Default to project root / cache directory
            base_dir = Path(__file__).parent.parent.parent
            cache_dir = base_dir / "cache"
            cache_dir.mkdir(exist_ok=True)
            l3_path = str(cache_dir / "l3_cache.db")

        self.l3_path = l3_path
        if not lazy_init:
            self._init_l3()
        else:
            logger.debug("L3 cache lazy initialization - will connect on first use")

    def _init_l3(self):
        """Initialize SQLite L3 cache table with 2026 production PRAGMAs."""
        if self._l3_initialized:
            return
        try:
            conn = sqlite3.connect(self.l3_path)

            # 2026 PRODUCTION PRAGMAs - Optimized for web workloads
            # See: https://www.sqlite.org/wal.html
            conn.execute(
                "PRAGMA journal_mode = WAL"
            )  # Write-Ahead Logging for concurrent reads
            conn.execute("PRAGMA synchronous = NORMAL")  # Balance safety/performance
            conn.execute(
                "PRAGMA cache_size = 10000"
            )  # 10MB page cache (was 2MB default)
            conn.execute("PRAGMA temp_store = MEMORY")  # Temp tables in RAM
            conn.execute("PRAGMA mmap_size = 268435456")  # 256MB memory-mapped I/O
            conn.execute("PRAGMA foreign_keys = ON")  # Data integrity
            conn.execute("PRAGMA busy_timeout = 5000")  # Wait up to 5s for locks

            conn.execute("""
                CREATE TABLE IF NOT EXISTS cache (
                    key TEXT PRIMARY KEY,
                    value BLOB,
                    expires_at INTEGER,
                    created_at INTEGER DEFAULT (strftime('%s', 'now'))
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_expires ON cache(expires_at)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_key ON cache(key)")
            conn.commit()
            conn.close()
            self._l3_initialized = True
            logger.info(f"L3 cache initialized with 2026 PRAGMAs: {self.l3_path}")
        except Exception as e:
            logger.warning(f"L3 cache initialization failed: {e}")

    def _l3_get(self, key: str) -> Optional[Any]:
        """Get from L3 SQLite cache."""
        if not self._l3_initialized:
            self._init_l3()
        try:
            conn = sqlite3.connect(self.l3_path)
            cursor = conn.execute(
                "SELECT value FROM cache WHERE key = ? AND expires_at > strftime('%s', 'now')",
                (key,),
            )
            row = cursor.fetchone()
            conn.close()

            if row:
                try:
                    # Use JSON exclusively for L3 persistence
                    return json.loads(row[0].decode("utf-8"))
                except (json.JSONDecodeError, UnicodeDecodeError):
                    # Legacy data or malformed JSON: Invalidate and return None
                    logger.debug(
                        f"Detected legacy or malformed L3 cache for key {key}. Invalidating."
                    )
                    return None
        except Exception as e:
            logger.debug(f"L3 get failed: {e}")
        return None

    def _l3_set(self, key: str, value: Any, ttl_seconds: int):
        """Set in L3 SQLite cache."""
        if not self._l3_initialized:
            self._init_l3()
        try:
            conn = sqlite3.connect(self.l3_path)
            expires = int(time.time()) + ttl_seconds
            conn.execute(
                "INSERT OR REPLACE INTO cache (key, value, expires_at) VALUES (?, ?, ?)",
                (key, json.dumps(value).encode(), expires),
            )
            conn.commit()
            conn.close()
        except Exception as e:
            logger.debug(f"L3 set failed: {e}")

    def _l3_invalidate(self, pattern: str):
        """Invalidate L3 cache entries matching pattern."""
        try:
            conn = sqlite3.connect(self.l3_path)
            conn.execute("DELETE FROM cache WHERE key LIKE ?", (f"%{pattern}%",))
            conn.commit()
            conn.close()
        except Exception as e:
            logger.debug(f"L3 invalidation failed: {e}")

    async def _l3_get_async(self, key: str) -> Optional[Any]:
        """
        2026 HYBRID: Try native async SQLite first, fall back to thread wrapper.
        """
        # Try native async if available
        try:
            from backend.services.sqlite_pool import (
                is_native_async_available,
                get_db_connection,
            )

            if is_native_async_available():
                async with get_db_connection() as conn:
                    cursor = await conn.execute(
                        "SELECT value FROM cache WHERE key = ? AND expires_at > strftime('%s', 'now')",
                        (key,),
                    )
                    row = await cursor.fetchone()
                    if row:
                        try:
                            return json.loads(row[0].decode("utf-8"))
                        except (json.JSONDecodeError, UnicodeDecodeError):
                            return None
                    return None
        except Exception as e:
            logger.debug(f"Native async L3 get failed, using thread fallback: {e}")

        # Fallback to thread wrapper
        return await asyncio.to_thread(self._l3_get, key)

    async def _l3_set_async(self, key: str, value: Any, ttl_seconds: int) -> None:
        """
        2026 HYBRID: Try native async SQLite first, fall back to thread wrapper.
        """
        # Try native async if available
        try:
            from backend.services.sqlite_pool import (
                is_native_async_available,
                get_db_connection,
            )

            if is_native_async_available():
                async with get_db_connection() as conn:
                    expires = int(time.time()) + ttl_seconds
                    await conn.execute(
                        "INSERT OR REPLACE INTO cache (key, value, expires_at) VALUES (?, ?, ?)",
                        (key, json.dumps(value).encode(), expires),
                    )
                    await conn.commit()
                    return
        except Exception as e:
            logger.debug(f"Native async L3 set failed, using thread fallback: {e}")

        # Fallback to thread wrapper
        await asyncio.to_thread(self._l3_set, key, value, ttl_seconds)

    async def _l3_invalidate_async(self, pattern: str) -> None:
        """
        2026 HYBRID: Try native async SQLite first, fall back to thread wrapper.
        """
        # Try native async if available
        try:
            from backend.services.sqlite_pool import (
                is_native_async_available,
                get_db_connection,
            )

            if is_native_async_available():
                async with get_db_connection() as conn:
                    await conn.execute(
                        "DELETE FROM cache WHERE key LIKE ?", (f"%{pattern}%",)
                    )
                    await conn.commit()
                    return
        except Exception as e:
            logger.debug(
                f"Native async L3 invalidate failed, using thread fallback: {e}"
            )

        # Fallback to thread wrapper
        await asyncio.to_thread(self._l3_invalidate, pattern)

    def _make_key(self, prefix: str, params: dict) -> str:
        """Deterministic cache key with collision-resistant hash."""
        param_str = json.dumps(params, sort_keys=True, default=str)
        hash_val = hashlib.md5(param_str.encode(), usedforsecurity=False).hexdigest()[
            :16
        ]
        return f"{prefix}:{hash_val}"

    async def get(self, key: str) -> Optional[Any]:
        """L1 → L2 → L3 cascade with automatic promotion."""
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
                val = await redis.get(f"l2:{key}")
                if val:
                    # Promote to L1
                    data = json.loads(val.decode("utf-8"))
                    self._l1_set(key, data, ttl_seconds=60)
                    self.redis_hits += 1
                    logger.debug(f"L2→L1 promotion: {key}")
                    return data
            except Exception as e:
                logger.warning(f"Redis L2 miss: {e}", exc_info=True)

        self.redis_misses += 1

        # L3 check (SQLite disk cache) - 2026 HYBRID: Native async with thread fallback
        # VALIDATION: Set DISABLE_L3_CACHE=1 to bypass L3 and prove blocking is the cause
        if DISABLE_L3_CACHE:
            l3_data = None
            logger.debug("VALIDATION: L3 cache bypassed - returning None")
        else:
            l3_data = await self._l3_get_async(
                key
            )  # Uses native async if available, else thread
        if l3_data is not None:
            # Promote to L1 and L2
            self._l1_set(key, l3_data, ttl_seconds=60)
            if redis:
                try:
                    await redis.setex(f"l2:{key}", 300, json.dumps(l3_data).encode())
                except Exception as e:
                    logger.error(f"L3→L2 promotion failed: {e}", exc_info=True)
            self.l3_hits += 1
            logger.debug(f"L3→L1/L2 promotion: {key}")
            return l3_data

        self.l3_misses += 1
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
        """Set all cache levels with configurable TTLs per tier."""
        # L1: In-memory (fastest)
        self._l1_set(key, value, l1_ttl)

        # L2: Redis (distributed)
        redis = get_redis_client()
        if redis:
            try:
                await redis.setex(f"l2:{key}", l2_ttl, json.dumps(value).encode())
            except Exception as e:
                logger.error(f"Redis L2 set failed: {e}", exc_info=True)

        # L3: SQLite disk (persistent) - 2026 HYBRID: Native async with thread fallback
        # VALIDATION: Set DISABLE_L3_CACHE=1 to bypass L3 writes
        if not DISABLE_L3_CACHE:
            await self._l3_set_async(key, value, l3_ttl)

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
        if inspect.iscoroutinefunction(compute):
            result = await compute()
        else:
            result = compute()

        # Store in cache
        await self.set(key, result, l1_ttl, l2_ttl)

        return result

    async def invalidate(self, pattern: str):
        """Invalidate cache entries matching pattern across all tiers."""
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
                keys = redis.keys(f"l2:*{pattern}*")
                if keys:
                    await redis.delete(*keys)
            except Exception as e:
                logger.warning(f"Redis invalidation failed: {e}")

        # L3 invalidation (SQLite) - 2026 HYBRID: Native async with thread fallback
        # VALIDATION: Set DISABLE_L3_CACHE=1 to skip L3 invalidation
        if not DISABLE_L3_CACHE:
            await self._l3_invalidate_async(pattern)

        logger.info(f"Cache invalidated for pattern: {pattern}")

    def get_stats(self) -> dict:
        """Get cache performance statistics across all tiers."""
        l1_total = self.l1_hits + self.l1_misses
        l1_rate = self.l1_hits / l1_total if l1_total > 0 else 0

        redis_total = self.redis_hits + self.redis_misses
        redis_rate = self.redis_hits / redis_total if redis_total > 0 else 0

        l3_total = self.l3_hits + self.l3_misses
        l3_rate = self.l3_hits / l3_total if l3_total > 0 else 0

        return {
            "l1_cache_size": len(self.l1_cache),
            "l1_size": len(self.l1_cache),  # alias for backward compat
            "l1_hit_rate": f"{l1_rate:.1%}",
            "l1_hits": self.l1_hits,
            "l1_misses": self.l1_misses,
            "l2_hit_rate": f"{redis_rate:.1%}",
            "l2_hits": self.redis_hits,
            "l2_misses": self.redis_misses,
            "l3_hit_rate": f"{l3_rate:.1%}",
            "l3_hits": self.l3_hits,
            "l3_misses": self.l3_misses,
            "l3_path": self.l3_path,
        }


# Global instance
intelligent_cache = IntelligentCache()


# Decorator for easy caching


def cached(prefix: str, l1_ttl: int = 60, l2_ttl: int = 300, l3_ttl: int = 3600):
    """
    Decorator to cache function results across all 3 tiers.

    Usage:
        @cached(prefix="campaigns", l1_ttl=60, l2_ttl=300, l3_ttl=3600)
        async def get_campaigns(city: str):
            return await fetch_from_db(city)
    """

    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # 2026 FIX: Deterministic cache key via JSON serialization
            # Previous: f"{prefix}:{func.__name__}:{args}:{kwargs}" leaked object
            # memory addresses into the key, causing permanent cache misses.
            try:
                key_parts = [str(a) for a in args]
                for k, v in sorted(kwargs.items()):
                    key_parts.append(f"{k}={v}")
                key_data = json.dumps(key_parts, sort_keys=True, default=str)
                key_hash = hashlib.md5(
                    key_data.encode(), usedforsecurity=False
                ).hexdigest()[:16]
                cache_key = f"{prefix}:{func.__name__}:{key_hash}"
            except (TypeError, ValueError):
                # Fallback for truly unserializable args — skip cache
                logger.debug(f"Cache key generation failed for {func.__name__}, skipping cache")
                return await func(*args, **kwargs)

            # Try to get from cache
            result = await intelligent_cache.get(cache_key)
            if result is not None:
                return result

            # Call function
            result = await func(*args, **kwargs)

            # Cache result to all tiers
            await intelligent_cache.set(cache_key, result, l1_ttl, l2_ttl, l3_ttl)

            return result

        return wrapper

    return decorator

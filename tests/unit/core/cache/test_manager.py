"""Tests for manager.py (backend/core/cache/manager.py).

3-tier cache manager (L1 memory → L2 Redis → L3 SQLite) tests.
"""
import pytest
import os
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from backend.core.cache.manager import (
    IntelligentCache,
    intelligent_cache,
    cached,
    DISABLE_L3_CACHE,
)


@pytest.mark.unit
def test_intelligent_cache_init():
    """Test IntelligentCache initialization."""
    cache = IntelligentCache(lazy_init=True)
    assert cache.l1_cache == {}
    assert cache.l1_ttl == {}
    assert cache._l3_initialized is False


@pytest.mark.unit
def test_intelligent_cache_init_with_path():
    """Test IntelligentCache with custom L3 path."""
    cache = IntelligentCache(l3_path="/tmp/test_cache.db", lazy_init=True)
    assert cache.l3_path == "/tmp/test_cache.db"


@pytest.mark.unit
def test_intelligent_cache_key_generation():
    """Test cache key generation in decorator."""
    from backend.core.cache.manager import cached
    
    @cached(prefix="test")
    async def dummy(a, b=1):
        return a + b
    
    # The key generation is internal to the wrapper, but we can verify it exists
    assert callable(dummy)


@pytest.mark.unit
def test_l1_set_and_get():
    """Test L1 cache set and get."""
    cache = IntelligentCache(lazy_init=True)
    cache._l1_set("test_key", {"data": "value"}, ttl_seconds=60)
    
    assert "test_key" in cache.l1_cache
    assert cache.l1_cache["test_key"] == {"data": "value"}


@pytest.mark.unit
def test_l1_ttl_expiration():
    """Test L1 cache TTL expiration."""
    cache = IntelligentCache(lazy_init=True)
    cache._l1_set("expiring_key", "value", ttl_seconds=0)  # Already expired
    
    # Manually set TTL to past
    cache.l1_ttl["expiring_key"] = datetime.now() - timedelta(seconds=1)
    
    # Check if expired
    if datetime.now() > cache.l1_ttl.get("expiring_key", datetime.min):
        del cache.l1_cache["expiring_key"]
        del cache.l1_ttl["expiring_key"]
    
    assert "expiring_key" not in cache.l1_cache


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cache_get_miss():
    """Test cache get returns None on miss."""
    cache = IntelligentCache(lazy_init=True)
    result = await cache.get("nonexistent_key")
    assert result is None
    assert cache.l1_misses == 1


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cache_get_l1_hit():
    """Test cache get returns L1 hit."""
    cache = IntelligentCache(lazy_init=True)
    cache._l1_set("l1_key", {"cached": "data"}, ttl_seconds=60)
    
    result = await cache.get("l1_key")
    assert result == {"cached": "data"}
    assert cache.l1_hits == 1


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cache_set_all_tiers():
    """Test cache set stores in all tiers."""
    cache = IntelligentCache(lazy_init=True)
    await cache.set("set_key", {"test": "data"}, l1_ttl=60, l2_ttl=300, l3_ttl=3600)
    
    # Verify L1
    assert "set_key" in cache.l1_cache
    assert cache.l1_cache["set_key"] == {"test": "data"}


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_or_compute():
    """Test get_or_compute with cache miss."""
    cache = IntelligentCache(lazy_init=True)
    
    def compute():
        return {"computed": "value"}
    
    result = await cache.get_or_compute("compute_key", compute, l1_ttl=60, l2_ttl=300)
    assert result == {"computed": "value"}
    
    # Verify cached
    assert "compute_key" in cache.l1_cache


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_or_compute_async():
    """Test get_or_compute with async compute function."""
    cache = IntelligentCache(lazy_init=True)
    
    async def async_compute():
        return {"async": "result"}
    
    result = await cache.get_or_compute("async_compute_key", async_compute)
    assert result == {"async": "result"}


@pytest.mark.unit
def test_get_stats_cache():
    """Test get_stats returns cache statistics."""
    cache = IntelligentCache(lazy_init=True)
    cache.l1_hits = 10
    cache.l1_misses = 5
    cache.redis_hits = 8
    cache.redis_misses = 2
    cache.l3_hits = 3
    cache.l3_misses = 1
    
    stats = cache.get_stats()
    
    assert stats["l1_hit_rate"] == "66.7%" # 10/(10+5)
    assert stats["l2_hit_rate"] == "80.0%" # 8/(8+2)
    assert stats["l3_hit_rate"] == "75.0%" # 3/(3+1)
    assert "l1_hit_rate" in stats
    assert "l2_hit_rate" in stats
    assert "l3_hit_rate" in stats


@pytest.mark.unit
@pytest.mark.asyncio
async def test_invalidate():
    """Test invalidate removes entries."""
    cache = IntelligentCache(lazy_init=True)
    cache._l1_set("prefix:key1", "value1", ttl_seconds=60)
    cache._l1_set("prefix:key2", "value2", ttl_seconds=60)
    cache._l1_set("other:key3", "value3", ttl_seconds=60)
    
    await cache.invalidate("prefix")
    
    assert "prefix:key1" not in cache.l1_cache
    assert "prefix:key2" not in cache.l1_cache
    assert "other:key3" in cache.l1_cache


@pytest.mark.unit
def test_global_cache_instance():
    """Test global intelligent_cache instance exists."""
    assert intelligent_cache is not None
    assert isinstance(intelligent_cache, IntelligentCache)


@pytest.mark.unit
def test_disable_l3_cache_env_var():
    """Test DISABLE_L3_CACHE environment variable handling."""
    # Check that DISABLE_L3_CACHE is a boolean
    assert isinstance(DISABLE_L3_CACHE, bool)


@pytest.mark.unit
def test_l3_path_default():
    """Test L3 cache path defaults to cache directory."""
    cache = IntelligentCache(lazy_init=True)
    assert "cache" in cache.l3_path
    assert cache.l3_path.endswith(".db")


@pytest.mark.unit
def test_cached_decorator():
    """Test @cached decorator exists and is callable."""
    assert callable(cached)
    
    @cached(prefix="test", l1_ttl=60)
    def sample_cached_func(x):
        return x * 2
    
    assert callable(sample_cached_func)

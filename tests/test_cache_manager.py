"""Tests for IntelligentCache - 3-tier caching system."""

import pytest
from unittest.mock import patch, MagicMock
import time


class TestIntelligentCacheL1:
    """Test L1 (in-memory) cache tier."""

    @pytest.mark.asyncio
    async def test_cache_set_and_get(self):
        """Basic set/get should work."""
        with patch("backend.services.clients.get_redis_client", return_value=None):
            from backend.services.cache_manager import IntelligentCache

            cache = IntelligentCache()
            await cache.set("test_key", {"data": "hello"})
            result = await cache.get("test_key")
            assert result == {"data": "hello"}

    @pytest.mark.asyncio
    async def test_cache_miss_returns_none(self):
        """Missing key should return None."""
        with patch("backend.services.clients.get_redis_client", return_value=None):
            from backend.services.cache_manager import IntelligentCache

            cache = IntelligentCache()
            result = await cache.get("nonexistent_key")
            assert result is None

    def test_cache_make_key_deterministic(self):
        """Same params should always produce the same key."""
        with patch("backend.services.clients.get_redis_client", return_value=None):
            from backend.services.cache_manager import IntelligentCache

            cache = IntelligentCache()
            k1 = cache._make_key("test", {"a": 1, "b": 2})
            k2 = cache._make_key("test", {"a": 1, "b": 2})
            assert k1 == k2

    def test_cache_make_key_different_params(self):
        """Different params should produce different keys."""
        with patch("backend.services.clients.get_redis_client", return_value=None):
            from backend.services.cache_manager import IntelligentCache

            cache = IntelligentCache()
            k1 = cache._make_key("test", {"a": 1})
            k2 = cache._make_key("test", {"a": 2})
            assert k1 != k2


class TestIntelligentCacheGetOrCompute:
    """Test get_or_compute pattern."""

    @pytest.mark.asyncio
    async def test_get_or_compute_computes_on_miss(self):
        """Should call compute function on cache miss."""
        with patch("backend.services.clients.get_redis_client", return_value=None):
            from backend.services.cache_manager import IntelligentCache

            cache = IntelligentCache()
            result = await cache.get_or_compute(
                "compute_test",
                lambda: {"computed": True},
            )
            assert result == {"computed": True}

    @pytest.mark.asyncio
    async def test_get_or_compute_uses_cache_on_hit(self):
        """Should return cached value on hit."""
        with patch("backend.services.clients.get_redis_client", return_value=None):
            from backend.services.cache_manager import IntelligentCache

            cache = IntelligentCache()
            await cache.set("cached_test", {"from_cache": True})

            call_count = 0

            def compute():
                nonlocal call_count
                call_count += 1
                return {"computed": True}

            result = await cache.get_or_compute("cached_test", compute)
            assert result == {"from_cache": True}
            assert call_count == 0  # compute was never called


class TestIntelligentCacheInvalidation:
    """Test cache invalidation."""

    @pytest.mark.asyncio
    async def test_invalidate_removes_matching_keys(self):
        """Invalidate should remove keys matching pattern."""
        with patch("backend.services.clients.get_redis_client", return_value=None):
            from backend.services.cache_manager import IntelligentCache

            cache = IntelligentCache()
            await cache.set("campaign:jaipur:1", {"data": 1})
            await cache.set("campaign:jaipur:2", {"data": 2})
            await cache.set("other:key", {"data": 3})

            await cache.invalidate("campaign")

            # Campaign keys should be gone
            assert await cache.get("campaign:jaipur:1") is None
            assert await cache.get("campaign:jaipur:2") is None


class TestIntelligentCacheStats:
    """Test cache statistics."""

    @pytest.mark.asyncio
    async def test_get_stats_returns_dict(self):
        """Stats should return hit/miss metrics."""
        with patch("backend.services.clients.get_redis_client", return_value=None):
            from backend.services.cache_manager import IntelligentCache

            cache = IntelligentCache()
            # Do some operations
            await cache.set("stat_test", {"data": 1})
            await cache.get("stat_test")
            await cache.get("miss_key")

            stats = cache.get_stats()
            assert isinstance(stats, dict)
            assert "l1_cache_size" in stats


class TestCachedDecorator:
    """Test the @cached decorator."""

    @pytest.mark.asyncio
    async def test_cached_decorator_basic(self):
        """Decorated function should cache results."""
        with patch("backend.services.clients.get_redis_client", return_value=None):
            from backend.services.cache_manager import cached, intelligent_cache

            # Clear any stale cached data for this test prefix
            await intelligent_cache.invalidate("test_decorator")
            call_count = 0

            @cached(prefix="test_decorator")
            async def my_func(x):
                nonlocal call_count
                call_count += 1
                return {"result": x}

            r1 = await my_func(42)
            assert r1 == {"result": 42}
            assert call_count == 1

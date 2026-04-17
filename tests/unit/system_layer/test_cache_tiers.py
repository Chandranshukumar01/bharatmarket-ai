"""3-tier cache (L1/L2/L3) tests for BharatMarket AI."""

import pytest
from unittest.mock import AsyncMock
from backend.core.cache.manager import IntelligentCache


@pytest.fixture
def cache(tmp_path):
    """Create cache instance with temp L3 database."""
    l3_path = str(tmp_path / "test_cache.db")
    return IntelligentCache(l3_path=l3_path)


@pytest.mark.asyncio
async def test_l1_cache_hit(cache):
    """Test L1 in-memory cache stores and returns data."""
    await cache.set("test:key", {"data": "value"}, l1_ttl=60)

    result = await cache.get("test:key")
    assert result == {"data": "value"}
    assert cache.l1_hits == 1


@pytest.mark.asyncio
async def test_l3_cache_persistence(cache):
    """Test L3 SQLite cache survives L1/L2 miss."""
    # Set value with L3 only
    await cache.set("l3:test", {"persistent": "data"}, l1_ttl=1, l2_ttl=1, l3_ttl=3600)

    # Clear L1
    cache.l1_cache.clear()
    cache.l1_ttl.clear()

    # Should still get from L3
    result = await cache.get("l3:test")
    assert result == {"persistent": "data"}
    assert cache.l3_hits == 1


@pytest.mark.asyncio
async def test_tier_promotion(cache):
    """Test L3 promotes to L1/L2 on hit."""
    await cache.set("promo:test", "value", l1_ttl=1, l2_ttl=1, l3_ttl=3600)

    # Clear L1
    cache.l1_cache.clear()

    # Get from L3, should promote to L1
    await cache.get("promo:test")

    # Next get should be L1 hit
    await cache.get("promo:test")
    assert cache.l1_hits >= 1


def test_cache_stats_structure(cache):
    """Test cache stats include all 3 tiers."""
    stats = cache.get_stats()

    assert "l1_hit_rate" in stats
    assert "l2_hit_rate" in stats
    assert "l3_hit_rate" in stats
    assert "l3_path" in stats

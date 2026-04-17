"""Tests for backend.core.cache.prediction module.

This module tests:
- festival_city_key function
- PredictionCacheEntry dataclass
- _calculate_festival_similarity function
- SemanticPredictionCache class
- cached decorator (async and sync)
- PredictionCache class
- get_prediction_cache function
- cache_prediction decorator
"""
import pytest
import json
import asyncio
from datetime import datetime
from unittest.mock import MagicMock, patch, AsyncMock
from typing import Any


# ============================================================================
# Tests for festival_city_key function
# ============================================================================

@pytest.mark.unit
def test_festival_city_key_basic():
    """Test basic festival/city key generation."""
    from backend.core.cache.prediction import festival_city_key
    
    result = festival_city_key("Diwali", "Jaipur")
    assert result == "prediction:diwali:jaipur"


@pytest.mark.unit
def test_festival_city_key_case_insensitive():
    """Test that festival_city_key normalizes case."""
    from backend.core.cache.prediction import festival_city_key
    
    result = festival_city_key("DIWALI", "JAIPUR")
    assert result == "prediction:diwali:jaipur"


@pytest.mark.unit
def test_festival_city_key_spaces_replaced():
    """Test that spaces in festival/city are replaced with underscores."""
    from backend.core.cache.prediction import festival_city_key
    
    result = festival_city_key("Holi Festival", "New Delhi")
    assert result == "prediction:holi_festival:new_delhi"


@pytest.mark.unit
def test_festival_city_key_strips_whitespace():
    """Test that whitespace is stripped from inputs."""
    from backend.core.cache.prediction import festival_city_key
    
    result = festival_city_key("  Diwali  ", "  Jaipur  ")
    assert result == "prediction:diwali:jaipur"


# ============================================================================
# Tests for PredictionCacheEntry dataclass
# ============================================================================

@pytest.mark.unit
def test_prediction_cache_entry_creation():
    """Test PredictionCacheEntry can be created with required fields."""
    from backend.core.cache.prediction import PredictionCacheEntry
    
    entry = PredictionCacheEntry(
        key="test:key",
        festival="diwali",
        city="jaipur",
        result={"prediction": "test"}
    )
    
    assert entry.key == "test:key"
    assert entry.festival == "diwali"
    assert entry.city == "jaipur"
    assert entry.result == {"prediction": "test"}
    assert entry.access_count == 0
    assert isinstance(entry.timestamp, datetime)


@pytest.mark.unit
def test_prediction_cache_entry_to_dict():
    """Test PredictionCacheEntry.to_dict method."""
    from backend.core.cache.prediction import PredictionCacheEntry
    
    entry = PredictionCacheEntry(
        key="test:key",
        festival="diwali",
        city="jaipur",
        result={"prediction": "test"},
        access_count=5
    )
    
    result = entry.to_dict()
    
    assert result["key"] == "test:key"
    assert result["festival"] == "diwali"
    assert result["city"] == "jaipur"
    assert result["access_count"] == 5
    assert "timestamp" in result


# ============================================================================
# Tests for SemanticPredictionCache class
# ============================================================================

@pytest.mark.unit
def test_semantic_prediction_cache_init():
    """Test SemanticPredictionCache initializes correctly."""
    from backend.core.cache.prediction import SemanticPredictionCache
    
    cache = SemanticPredictionCache()
    
    assert cache.stats["exact_hits"] == 0
    assert cache.stats["semantic_hits"] == 0
    assert cache.stats["misses"] == 0
    assert cache.stats["total_lookups"] == 0
    assert len(cache._semantic_entries) == 0


@pytest.mark.unit
def test_semantic_prediction_cache_get_stats_empty():
    """Test get_stats with no lookups."""
    from backend.core.cache.prediction import SemanticPredictionCache
    
    cache = SemanticPredictionCache()
    stats = cache.get_stats()
    
    assert stats["exact_hits"] == 0
    assert stats["semantic_hits"] == 0
    assert stats["misses"] == 0
    assert stats["total_lookups"] == 0
    assert stats["hit_rate"] == 0
    assert stats["semantic_hit_rate"] == 0
    assert stats["cache_size"] == 0


@pytest.mark.unit
def test_semantic_prediction_cache_get_stats_with_hits():
    """Test get_stats with some hits recorded."""
    from backend.core.cache.prediction import SemanticPredictionCache
    
    cache = SemanticPredictionCache()
    cache.stats["exact_hits"] = 5
    cache.stats["semantic_hits"] = 3
    cache.stats["total_lookups"] = 10
    
    stats = cache.get_stats()
    
    assert stats["hit_rate"] == 0.8  # (5+3)/10
    assert stats["semantic_hit_rate"] == 0.3  # 3/10


@pytest.mark.asyncio
@pytest.mark.unit
async def test_semantic_prediction_cache_find_semantic_match_no_entries():
    """Test find_semantic_match returns None when cache is empty."""
    from backend.core.cache.prediction import SemanticPredictionCache
    
    cache = SemanticPredictionCache()
    result = await cache.find_semantic_match("Diwali", "Jaipur")
    
    assert result is None


@pytest.mark.asyncio
@pytest.mark.unit
async def test_semantic_prediction_cache_store_and_retrieve():
    """Test storing and retrieving from semantic cache."""
    from backend.core.cache.prediction import SemanticPredictionCache, PredictionCacheEntry
    
    cache = SemanticPredictionCache()
    
    # Store an entry
    await cache.store("key:1", "diwali", "jaipur", {"result": "test"})
    
    # Should have one entry
    assert len(cache._semantic_entries) == 1
    
    # Find should work with exact match
    result = await cache.find_semantic_match("diwali", "jaipur", threshold=0.9)
    assert result is not None
    assert result.festival == "diwali"
    assert result.city == "jaipur"
    assert result.result == {"result": "test"}


@pytest.mark.unit
def test_semantic_prediction_cache_clear():
    """Test clear method removes all entries."""
    from backend.core.cache.prediction import SemanticPredictionCache
    
    cache = SemanticPredictionCache()
    
    # Add a mock entry
    cache._semantic_entries["test"] = MagicMock()
    assert len(cache._semantic_entries) == 1
    
    cache.clear()
    assert len(cache._semantic_entries) == 0


# ============================================================================
# Tests for _calculate_festival_similarity function
# ============================================================================

@pytest.mark.unit
@patch("backend.core.cache.prediction.calculate_semantic_similarity")
def test_calculate_festival_similarity_exact_match(mock_similarity):
    """Test similarity calculation with exact matches."""
    from backend.core.cache.prediction import _calculate_festival_similarity
    
    mock_similarity.return_value = 1.0
    
    result = _calculate_festival_similarity("Diwali", "Jaipur", "Diwali", "Jaipur")
    
    assert result == 1.0
    assert mock_similarity.call_count == 2


@pytest.mark.unit
@patch("backend.core.cache.prediction.calculate_semantic_similarity")
def test_calculate_festival_similarity_different(mock_similarity):
    """Test similarity calculation with different values."""
    from backend.core.cache.prediction import _calculate_festival_similarity
    
    mock_similarity.side_effect = [0.9, 0.8]  # festival sim, city sim
    
    result = _calculate_festival_similarity("Diwali", "Jaipur", "Holi", "Mumbai")
    
    # Weighted: 0.4 * 0.9 + 0.6 * 0.8 = 0.36 + 0.48 = 0.84
    assert result == pytest.approx(0.84, abs=1e-10)


# ============================================================================
# Tests for PredictionCache class
# ============================================================================

@pytest.mark.unit
@patch("backend.core.cache.prediction.get_redis_client")
def test_prediction_cache_init(mock_get_redis):
    """Test PredictionCache initialization."""
    from backend.core.cache.prediction import PredictionCache
    
    mock_redis = MagicMock()
    mock_get_redis.return_value = mock_redis
    
    cache = PredictionCache()
    
    assert cache.redis == mock_redis


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.core.cache.prediction.get_redis_client")
async def test_prediction_cache_get_prediction_hit(mock_get_redis):
    """Test get_prediction with cache hit."""
    from backend.core.cache.prediction import PredictionCache
    
    mock_redis = MagicMock()
    mock_redis.get.return_value = json.dumps({"prediction": "test"})
    mock_get_redis.return_value = mock_redis
    
    cache = PredictionCache()
    result = await cache.get_prediction("Diwali", "Jaipur")
    
    assert result == {"prediction": "test"}
    mock_redis.get.assert_called_once_with("prediction:diwali:jaipur")


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.core.cache.prediction.get_redis_client")
async def test_prediction_cache_get_prediction_miss(mock_get_redis):
    """Test get_prediction with cache miss."""
    from backend.core.cache.prediction import PredictionCache
    
    mock_redis = MagicMock()
    mock_redis.get.return_value = None
    mock_get_redis.return_value = mock_redis
    
    cache = PredictionCache()
    result = await cache.get_prediction("Diwali", "Jaipur")
    
    assert result is None


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.core.cache.prediction.get_redis_client")
async def test_prediction_cache_get_prediction_no_redis(mock_get_redis):
    """Test get_prediction when Redis is unavailable."""
    from backend.core.cache.prediction import PredictionCache
    
    mock_get_redis.return_value = None
    
    cache = PredictionCache()
    result = await cache.get_prediction("Diwali", "Jaipur")
    
    assert result is None


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.core.cache.prediction.get_redis_client")
async def test_prediction_cache_set_prediction_success(mock_get_redis):
    """Test set_prediction success case."""
    from backend.core.cache.prediction import PredictionCache
    
    mock_redis = MagicMock()
    mock_get_redis.return_value = mock_redis
    
    cache = PredictionCache()
    prediction = {"demand": "high", "confidence": 0.9}
    result = await cache.set_prediction("Diwali", "Jaipur", prediction)
    
    assert result is True
    mock_redis.setex.assert_called_once()


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.core.cache.prediction.get_redis_client")
async def test_prediction_cache_set_prediction_no_redis(mock_get_redis):
    """Test set_prediction when Redis is unavailable."""
    from backend.core.cache.prediction import PredictionCache
    
    mock_get_redis.return_value = None
    
    cache = PredictionCache()
    result = await cache.set_prediction("Diwali", "Jaipur", {"test": "data"})
    
    assert result is False


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.core.cache.prediction.get_redis_client")
async def test_prediction_cache_invalidate_success(mock_get_redis):
    """Test invalidate_prediction success case."""
    from backend.core.cache.prediction import PredictionCache
    
    mock_redis = MagicMock()
    mock_get_redis.return_value = mock_redis
    
    cache = PredictionCache()
    result = await cache.invalidate_prediction("Diwali", "Jaipur")
    
    assert result is True
    mock_redis.delete.assert_called_once_with("prediction:diwali:jaipur")


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.core.cache.prediction.get_redis_client")
async def test_prediction_cache_get_cache_stats_success(mock_get_redis):
    """Test get_cache_stats with available Redis."""
    from backend.core.cache.prediction import PredictionCache
    
    mock_redis = MagicMock()
    mock_redis.info.return_value = {
        "used_memory_human": "1.5M",
        "connected_clients": 5,
        "keyspace_hits": 100,
        "keyspace_misses": 25
    }
    mock_get_redis.return_value = mock_redis
    
    cache = PredictionCache()
    stats = cache.get_cache_stats()
    
    assert stats["available"] is True
    assert stats["used_memory_human"] == "1.5M"
    assert stats["connected_clients"] == 5
    assert stats["hit_rate"] == 0.8  # 100/(100+25)


@pytest.mark.unit
@patch("backend.core.cache.prediction.get_redis_client")
def test_prediction_cache_get_cache_stats_no_redis(mock_get_redis):
    """Test get_cache_stats when Redis is unavailable."""
    from backend.core.cache.prediction import PredictionCache
    
    mock_get_redis.return_value = None
    
    cache = PredictionCache()
    stats = cache.get_cache_stats()
    
    assert stats["available"] is False


# ============================================================================
# Tests for get_prediction_cache function
# ============================================================================

@pytest.mark.unit
@patch("backend.core.cache.prediction.get_redis_client")
def test_get_prediction_cache_singleton(mock_get_redis):
    """Test get_prediction_cache returns singleton."""
    from backend.core.cache.prediction import get_prediction_cache
    
    # Reset singleton for test
    import backend.core.cache.prediction as pred_module
    pred_module._prediction_cache = None
    
    mock_get_redis.return_value = MagicMock()
    
    cache1 = get_prediction_cache()
    cache2 = get_prediction_cache()
    
    assert cache1 is cache2


# ============================================================================
# Tests for cached decorator (async)
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.core.cache.prediction.get_redis_client")
@patch("backend.core.cache.prediction.get_prediction_singleflight")
async def test_cached_decorator_async_with_cache_hit(mock_singleflight, mock_get_redis):
    """Test cached decorator with async function and cache hit."""
    from backend.core.cache.prediction import cached
    
    mock_redis = MagicMock()
    mock_redis.get.return_value = json.dumps({"result": "cached"})
    mock_get_redis.return_value = mock_redis
    
    @cached(ttl=3600)
    async def sample_prediction_func(festival: str, city: str):
        return {"result": "computed"}
    
    result = await sample_prediction_func("Diwali", "Jaipur")
    
    assert result["result"] == {"result": "cached"}
    assert result["cached"] is True
    assert result["match_type"] == "exact"


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.core.cache.prediction.get_redis_client")
@patch("backend.core.cache.prediction.get_prediction_singleflight")
async def test_cached_decorator_async_no_cache(mock_singleflight, mock_get_redis):
    """Test cached decorator with async function and no cache."""
    from backend.core.cache.prediction import cached
    
    mock_redis = MagicMock()
    mock_redis.get.return_value = None
    mock_get_redis.return_value = mock_redis
    
    # Setup singleflight mock
    mock_sf = MagicMock()
    async def mock_do(key, func):
        return await func()
    mock_sf.do = mock_do
    mock_singleflight.return_value = mock_sf
    
    @cached(ttl=3600, semantic_check=False)
    async def sample_prediction_func(festival: str, city: str):
        return {"result": "computed"}
    
    result = await sample_prediction_func("Diwali", "Jaipur")
    
    assert result["result"] == {"result": "computed"}
    assert result["cached"] is False
    assert result["match_type"] == "miss"


# ============================================================================
# Tests for cached decorator (sync)
# ============================================================================

@pytest.mark.unit
@patch("backend.core.cache.prediction.get_redis_client")
def test_cached_decorator_sync_with_cache_hit(mock_get_redis):
    """Test cached decorator with sync function and cache hit."""
    from backend.core.cache.prediction import cached
    
    mock_redis = MagicMock()
    mock_redis.get.return_value = json.dumps({"result": "cached"})
    mock_get_redis.return_value = mock_redis
    
    @cached(ttl=3600)
    def sample_prediction_func(festival: str, city: str):
        return {"result": "computed"}
    
    result = sample_prediction_func("Diwali", "Jaipur")
    
    assert result["result"] == {"result": "cached"}
    assert result["cached"] is True


@pytest.mark.unit
@patch("backend.core.cache.prediction.get_redis_client")
def test_cached_decorator_sync_no_cache(mock_get_redis):
    """Test cached decorator with sync function and no cache."""
    from backend.core.cache.prediction import cached
    
    mock_redis = MagicMock()
    mock_redis.get.return_value = None
    mock_get_redis.return_value = mock_redis
    
    @cached(ttl=3600)
    def sample_prediction_func(festival: str, city: str):
        return {"result": "computed"}
    
    result = sample_prediction_func("Diwali", "Jaipur")
    
    assert result["result"] == {"result": "computed"}
    assert result["cached"] is False


# ============================================================================
# Tests for cache_prediction decorator
# ============================================================================

@pytest.mark.unit
def test_cache_prediction_decorator():
    """Test cache_prediction decorator exists and is callable."""
    from backend.core.cache.prediction import cache_prediction
    
    # Just verify it can be imported and called
    decorator = cache_prediction(ttl=3600)
    assert callable(decorator)


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.core.cache.prediction.get_redis_client")
@patch("backend.core.cache.prediction.get_prediction_singleflight")
@patch("backend.core.cache.prediction.get_prediction_cache", return_value=None)
async def test_cache_prediction_decorator_usage(mock_get_cache, mock_singleflight, mock_get_redis):
    """Test cache_prediction decorator on async function.
    
    FIX: also patch get_prediction_cache to None so the semantic cache layer
    is skipped and the real function result is returned directly.
    """
    # Clear module-level singleton to prevent cross-test pollution
    from backend.core.cache.prediction import cache_prediction, semantic_prediction_cache
    semantic_prediction_cache._semantic_entries.clear()
    
    mock_redis = MagicMock()
    mock_redis.get.return_value = None
    mock_get_redis.return_value = mock_redis
    
    mock_sf = MagicMock()
    async def mock_do(key, func):
        return await func()
    mock_sf.do = mock_do
    mock_singleflight.return_value = mock_sf
    
    @cache_prediction(ttl=3600)
    async def predict_demand(festival: str, city: str):
        return {"demand": "high", "confidence": 0.95}
    
    result = await predict_demand("Diwali", "Jaipur")
    
    # Handle wrapped result from 2026 decorator
    if isinstance(result, dict) and "result" in result:
        actual_result = result["result"]
    else:
        actual_result = result

    assert isinstance(actual_result, dict)
    assert actual_result["demand"] == "high"


# ============================================================================
# Tests for constants
# ============================================================================

@pytest.mark.unit
def test_semantic_cache_enabled():
    """Test SEMANTIC_CACHE_ENABLED constant."""
    from backend.core.cache.prediction import SEMANTIC_CACHE_ENABLED
    assert SEMANTIC_CACHE_ENABLED is True


@pytest.mark.unit
def test_semantic_similarity_threshold():
    """Test SEMANTIC_SIMILARITY_THRESHOLD constant."""
    from backend.core.cache.prediction import SEMANTIC_SIMILARITY_THRESHOLD
    assert SEMANTIC_SIMILARITY_THRESHOLD == 0.90


@pytest.mark.unit
def test_max_semantic_entries():
    """Test MAX_SEMANTIC_ENTRIES constant."""
    from backend.core.cache.prediction import MAX_SEMANTIC_ENTRIES
    assert MAX_SEMANTIC_ENTRIES == 500
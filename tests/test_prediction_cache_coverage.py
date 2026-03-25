"""Targeted coverage for prediction_cache.py."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
import json
import datetime
from backend.services.prediction_cache import (
    PredictionCache,
    SemanticPredictionCache,
    PredictionCacheEntry,
    festival_city_key,
    get_prediction_cache,
    _calculate_festival_similarity
)


class TestPredictionCacheCoverage:

    def test_festival_city_key(self):
        assert festival_city_key("Diwali", "Jaipur") == "prediction:diwali:jaipur"
        # Since replace(" ", "_") happens before strip() in the code, spaces become underscores
        assert festival_city_key("Holi Celebration", " Mumbai ") == "prediction:holi_celebration:_mumbai_"

    def test_cache_entry_to_dict(self):
        entry = PredictionCacheEntry(
            key="k1", festival="f1", city="c1", result={"r": 1}
        )
        d = entry.to_dict()
        assert d["key"] == "k1"
        assert "timestamp" in d

    def test_calculate_festival_similarity(self):
        # We mock calculate_semantic_similarity to control the output
        with patch("backend.services.prediction_cache.calculate_semantic_similarity", side_effect=[1.0, 0.9]):
             score = _calculate_festival_similarity("f1", "c1", "f2", "c2")
             # (0.4 * 1.0) + (0.6 * 0.9) = 0.4 + 0.54 = 0.94
             assert score == pytest.approx(0.94)

    @pytest.mark.asyncio
    async def test_prediction_cache_get_hit(self):
        cache = PredictionCache()
        cached_data = {"predicted_uplift": 20.0}
        with patch.object(cache, 'redis') as mock_redis:
            mock_redis.get.return_value = json.dumps(cached_data)
            result = await cache.get_prediction("diwali", "jaipur")
            assert result == cached_data

    @pytest.mark.asyncio
    async def test_prediction_cache_get_miss(self):
        cache = PredictionCache()
        with patch.object(cache, 'redis') as mock_redis:
            mock_redis.get.return_value = None
            result = await cache.get_prediction("diwali", "jaipur")
            assert result is None

    @pytest.mark.asyncio
    async def test_prediction_cache_set(self):
        cache = PredictionCache()
        with patch.object(cache, 'redis') as mock_redis:
            await cache.set_prediction("diwali", "jaipur", {"res": 1})
            assert mock_redis.setex.called

    @pytest.mark.asyncio
    async def test_prediction_cache_invalidate(self):
        cache = PredictionCache()
        with patch.object(cache, 'redis') as mock_redis:
            await cache.invalidate_prediction("diwali", "jaipur")
            assert mock_redis.delete.called

    def test_semantic_cache_store_and_find(self):
        semantic_cache = SemanticPredictionCache()
        semantic_cache.store("key1", "Diwali", "Jaipur", {"data": 1})
        
        # Exact semantic match (1.0 similarity)
        with patch("backend.services.prediction_cache._calculate_festival_similarity", return_value=1.0):
            match = semantic_cache.find_semantic_match("Diwali", "Jaipur")
            assert match is not None
            assert match.result == {"data": 1}

    def test_semantic_cache_no_match(self):
        semantic_cache = SemanticPredictionCache()
        semantic_cache.store("key1", "Diwali", "Jaipur", {"data": 1})
        
        with patch("backend.services.prediction_cache._calculate_festival_similarity", return_value=0.5):
            match = semantic_cache.find_semantic_match("Holi", "Delhi", threshold=0.8)
            assert match is None

    @pytest.mark.asyncio
    async def test_cached_decorator_async(self):
        from backend.services.prediction_cache import cached
        
        @cached(prefix="test")
        async def dummy_fn(a, b):
            return {"val": a + b}
            
        with patch("backend.services.prediction_cache.get_redis_client", return_value=None):
            # Should be a miss but return the wrapped result structure
            res = await dummy_fn(1, 2)
            assert res["result"] == {"val": 3}
            assert res["cached"] is False

    def test_get_prediction_cache_singleton(self):
        c1 = get_prediction_cache()
        c2 = get_prediction_cache()
        assert c1 is c2

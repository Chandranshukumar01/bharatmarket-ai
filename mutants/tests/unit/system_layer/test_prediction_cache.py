import pytest
import unittest.mock as mock
import json
from backend.domain.prediction.cache import (
    PredictionCache,
    cached,
    get_prediction_cache,
)


@pytest.fixture
def mock_redis():
    mr = mock.Mock()
    mr.get.return_value = None
    return mr


@pytest.mark.asyncio
async def test_cached_decorator_async_hit(mock_redis):
    """Test async decorator cache hit."""
    mock_redis.get.return_value = json.dumps({"foo": "bar"})

    with mock.patch(
        "backend.domain.prediction.cache.get_redis_client",
        return_value=mock_redis,
        create=True,
    ):

        @cached(prefix="test")
        async def my_func(a, b):
            return {"computed": True}

        result = await my_func(1, 2)
        assert result["cached"] is True
        assert result["result"] == {"foo": "bar"}
        # Ensure func was NOT called
        # We check this by seeing if the result is from cache vs compute


@pytest.mark.asyncio
async def test_cached_decorator_async_miss(mock_redis):
    """Test async decorator cache miss."""
    mock_redis.get.return_value = None

    with mock.patch(
        "backend.domain.prediction.cache.get_redis_client",
        return_value=mock_redis,
        create=True,
    ):

        @cached(prefix="test")
        async def my_func(a, b):
            return {"computed": True}

        result = await my_func(1, 2)
        assert result["cached"] is False
        assert result["result"] == {"computed": True}
        mock_redis.setex.assert_called_once()


def test_cached_decorator_sync_hit(mock_redis):
    """Test sync decorator cache hit."""
    mock_redis.get.return_value = json.dumps({"foo": "bar"})

    with mock.patch(
        "backend.domain.prediction.cache.get_redis_client",
        return_value=mock_redis,
        create=True,
    ):

        @cached(prefix="test")
        def my_sync_func():
            return {"computed": True}

        result = my_sync_func()
        assert result["cached"] is True
        assert result["result"] == {"foo": "bar"}


@pytest.mark.asyncio
async def test_prediction_cache_singleton():
    """Test singleton integrity."""
    cache1 = get_prediction_cache()
    cache2 = get_prediction_cache()
    assert cache1 is cache2


@pytest.mark.asyncio
async def test_prediction_cache_get_set(mock_redis):
    """Test PredictionCache instance get/set."""
    pc = PredictionCache()
    pc.redis = mock_redis

    # Test set
    await pc.set_prediction("fest", "city", {"data": 1})
    mock_redis.setex.assert_called()

    # Test get
    mock_redis.get.return_value = json.dumps({"data": 1})
    res = await pc.get_prediction("fest", "city")
    assert res == {"data": 1}


@pytest.mark.asyncio
async def test_cache_stats(mock_redis):
    """Test cache statistics parsing."""
    mock_redis.info.return_value = {
        "used_memory_human": "1MB",
        "connected_clients": 5,
        "keyspace_hits": 10,
        "keyspace_misses": 10,
    }
    pc = PredictionCache()
    pc.redis = mock_redis

    stats = pc.get_cache_stats()
    assert stats["available"] is True
    assert stats["hit_rate"] == 0.5

"""Unit tests for Prediction Cache."""

import pytest
import json
import asyncio
from unittest.mock import patch, MagicMock
from apps.backend.services.prediction_cache import (
    PredictionCache, 
    festival_city_key, 
    get_prediction_cache,
    cached
)

@pytest.fixture
def mock_redis():
    """Fixture for mocked Redis client."""
    with patch("backend.services.prediction_cache.get_redis_client") as mock_get:
        client = MagicMock()
        mock_get.return_value = client
        yield client

def test_festival_city_key():
    """Verify cache key generation."""
    key = festival_city_key("Diwali", "Mumbai")
    assert key == "prediction:diwali:mumbai"

@pytest.mark.asyncio
async def test_cached_decorator_async(mock_redis):
    """Test async cached decorator."""
    mock_redis.get.return_value = None  # Cache miss
    
    call_count = 0
    @cached(prefix="test")
    async def sample_async(name):
        nonlocal call_count
        call_count += 1
        return {"data": name}
    
    # 1. First call (miss)
    result = await sample_async("world")
    assert result["result"] == {"data": "world"}
    assert result["cached"] is False
    assert call_count == 1
    mock_redis.setex.assert_called_once()
    
    # 2. Second call (hit)
    mock_redis.get.return_value = json.dumps({"data": "world"}).encode()
    result = await sample_async("world")
    assert result["result"] == {"data": "world"}
    assert result["cached"] is True
    assert call_count == 1  # Logic not re-executed

def test_cached_decorator_sync(mock_redis):
    """Test sync cached decorator."""
    mock_redis.get.return_value = None
    
    @cached(prefix="test_sync")
    def sample_sync(val):
        return val * 2
    
    result = sample_sync(10)
    assert result["result"] == 20
    assert result["cached"] is False
    
    mock_redis.get.return_value = json.dumps(20).encode()
    result = sample_sync(10)
    assert result["result"] == 20
    assert result["cached"] is True

@pytest.mark.asyncio
async def test_prediction_cache_methods(mock_redis):
    """Test basic PredictionCache class methods."""
    pc = PredictionCache()
    
    # get_prediction
    mock_redis.get.return_value = json.dumps({"p": 1}).encode()
    pred = await pc.get_prediction("holi", "delhi")
    assert pred == {"p": 1}
    
    # set_prediction
    await pc.set_prediction("holi", "delhi", {"p": 2})
    mock_redis.setex.assert_called_with("prediction:holi:delhi", 86400, '{"p": 2}')
    
    # invalidate_prediction
    await pc.invalidate_prediction("holi", "delhi")
    mock_redis.delete.assert_called_with("prediction:holi:delhi")

def test_get_cache_stats(mock_redis):
    """Test cache statistics retrieval."""
    pc = PredictionCache()
    
    # Simulate Redis being available
    mock_redis.info.return_value = {
        "used_memory_human": "100K",
        "connected_clients": 5,
        "keyspace_hits": 80,
        "keyspace_misses": 20
    }
    
    stats = pc.get_cache_stats()
    assert stats["available"] is True
    assert stats["hit_rate"] == 0.8
    
    # Simulate Redis being unavailable
    with patch("backend.services.prediction_cache.get_redis_client", return_value=None):
        pc_no_redis = PredictionCache()
        assert pc_no_redis.get_cache_stats() == {"available": False}

@pytest.mark.asyncio
async def test_cached_decorator_kwargs_and_builder(mock_redis):
    """Test cached decorator with custom key builder and kwargs."""
    # 1. Custom key builder
    builder = lambda *a, **kw: "custom_key"
    @cached(key_builder=builder)
    async def func_with_builder():
        return "ok"
    
    mock_redis.get.return_value = None
    await func_with_builder()
    mock_redis.setex.assert_called_with("custom_key", 86400, '"ok"')
    
    # 2. Kwargs in default key generation
    @cached(prefix="kw")
    async def func_with_kw(a, b=1):
        return a + b
    
    mock_redis.get.return_value = None
    await func_with_kw(10, b=20)
    # Default key: "kw:func_with_kw:10:b:20"
    mock_redis.setex.assert_called_with("kw:func_with_kw:10:b:20", 86400, "30")

def test_cached_decorator_errors(mock_redis):
    """Test error handling in cached decorator."""
    mock_redis.get.side_effect = Exception("Read Error")
    mock_redis.setex.side_effect = Exception("Write Error")
    
    @cached(prefix="err")
    def fail_sync():
        return "fail"
    
    # Should not raise exception
    result = fail_sync()
    assert result["result"] == "fail"
    assert result["cached"] is False

@pytest.mark.asyncio
async def test_prediction_cache_redis_none():
    """Test PredictionCache when Redis client is None."""
    with patch("backend.services.prediction_cache.get_redis_client", return_value=None):
        pc = PredictionCache()
        assert await pc.get_prediction("f", "c") is None
        assert await pc.set_prediction("f", "c", {}) is False
        assert await pc.invalidate_prediction("f", "c") is False

@pytest.mark.asyncio
async def test_prediction_cache_errors(mock_redis):
    """Test error handling in PredictionCache methods."""
    pc = PredictionCache()
    
    mock_redis.get.side_effect = Exception("error")
    assert await pc.get_prediction("f", "c") is None
    
    mock_redis.setex.side_effect = Exception("error")
    assert await pc.set_prediction("f", "c", {}) is False
    
    mock_redis.delete.side_effect = Exception("error")
    assert await pc.invalidate_prediction("f", "c") is False

def test_cache_stats_error(mock_redis):
    """Test error in get_cache_stats."""
    pc = PredictionCache()
    mock_redis.info.side_effect = Exception("info error")
    stats = pc.get_cache_stats()
    assert stats["available"] is False
    assert "info error" in stats["error"]

def test_cache_prediction_decorator(mock_redis):
    """Test convenience decorator."""
    from backend.services.prediction_cache import cache_prediction
    
    @cache_prediction()
    async def pred_func(festival, city):
        return {"val": 1}
    
    # This should call festival_city_key internally
    # prediction:diwali:mumbai
    asyncio.run(pred_func("Diwali", "Mumbai"))
    mock_redis.setex.assert_called_with("prediction:diwali:mumbai", 86400, '{"val": 1}')

@pytest.mark.asyncio
async def test_cached_decorator_async_errors(mock_redis):
    """Test error handling in async cached decorator."""
    mock_redis.get.side_effect = Exception("Read Error")
    mock_redis.setex.side_effect = Exception("Write Error")
    
    @cached(prefix="err_async")
    async def fail_async():
        return "fail"
    
    result = await fail_async()
    assert result["result"] == "fail"
    assert result["cached"] is False

def test_cached_decorator_sync_kwargs_and_builder(mock_redis):
    """Test sync cached decorator with custom key builder and kwargs."""
    # 1. Custom key builder
    builder = lambda *a, **kw: "custom_sync_key"
    @cached(key_builder=builder)
    def func_sync_builder():
        return "ok"
    
    mock_redis.get.return_value = None
    func_sync_builder()
    mock_redis.setex.assert_called_with("custom_sync_key", 86400, '"ok"')
    
    # 2. Kwargs in default key generation
    @cached(prefix="kw_sync")
    def func_sync_kw(a, b=1):
        return a + b
    
    mock_redis.get.return_value = None
    func_sync_kw(10, b=20)
    mock_redis.setex.assert_called_with("kw_sync:func_sync_kw:10:b:20", 86400, "30")

def test_singleton_instance():
    """Verify global singleton instance."""
    pc1 = get_prediction_cache()
    pc2 = get_prediction_cache()
    assert pc1 is pc2
    assert isinstance(pc1, PredictionCache)

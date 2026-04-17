"""Tests for redis_instrumented.py (backend/infrastructure/redis_instrumented.py).

Instrumented Redis client wrapper with Prometheus metrics tests.
"""
import pytest
from unittest.mock import MagicMock, AsyncMock, patch

from backend.infrastructure.redis_instrumented import (
    instrument_redis_method,
    METRICS_AVAILABLE,
)


@pytest.mark.unit
def test_instrument_redis_method_decorator():
    """Test instrument_redis_method decorator exists."""
    assert callable(instrument_redis_method)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_instrument_redis_method_without_metrics():
    """Test decorator works when metrics not available."""
    with patch('backend.infrastructure.redis_instrumented.METRICS_AVAILABLE', False):
        @instrument_redis_method("get")
        async def mock_redis_get(key):
            return "value"
        
        result = await mock_redis_get("test_key")
        assert result == "value"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_instrument_redis_method_with_hit():
    """Test decorator with metrics unavailable - should still work."""
    # When METRICS_AVAILABLE is False, decorator just passes through
    with patch('backend.infrastructure.redis_instrumented.METRICS_AVAILABLE', False):
        @instrument_redis_method("get")
        async def mock_redis_get(key):
            return "cached_value"
        
        result = await mock_redis_get("test_key")
        
        assert result == "cached_value"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_instrument_redis_method_with_miss():
    """Test decorator with metrics unavailable - should still work."""
    with patch('backend.infrastructure.redis_instrumented.METRICS_AVAILABLE', False):
        @instrument_redis_method("get")
        async def mock_redis_get(key):
            return None
        
        result = await mock_redis_get("test_key")
        
        assert result is None


@pytest.mark.unit
@pytest.mark.asyncio
async def test_instrument_redis_method_set_success():
    """Test decorator with metrics unavailable - should still work."""
    with patch('backend.infrastructure.redis_instrumented.METRICS_AVAILABLE', False):
        @instrument_redis_method("set")
        async def mock_redis_set(key, value):
            return True
        
        result = await mock_redis_set("key", "value")
        
        assert result is True


@pytest.mark.unit
@pytest.mark.asyncio
async def test_instrument_redis_method_error():
    """Test decorator propagates errors even with metrics unavailable."""
    with patch('backend.infrastructure.redis_instrumented.METRICS_AVAILABLE', False):
        @instrument_redis_method("get")
        async def mock_redis_get_error(key):
            raise ConnectionError("Redis connection failed")
        
        with pytest.raises(ConnectionError):
            await mock_redis_get_error("key")


@pytest.mark.unit
def test_metrics_available_constant():
    """Test METRICS_AVAILABLE constant is defined."""
    assert isinstance(METRICS_AVAILABLE, bool)

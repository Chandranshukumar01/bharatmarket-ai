"""Tests for Idempotency layer - Industrial-grade coverage.

Based on the actual implementation in backend.core.security.idempotency.
"""

import hashlib
import json
import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from datetime import datetime
from backend.core.security.idempotency import IdempotencyManager, with_idempotency, IdempotencyError

@pytest.fixture
def mock_redis():
    with patch('backend.core.security.idempotency.get_redis_client') as mock_get:
        client = MagicMock()
        mock_get.return_value = client
        yield client

@pytest.mark.unit
class TestIdempotencyManager:
    """Tests for IdempotencyManager implementation."""
    
    def test_initialization(self, mock_redis):
        """Test idempotency service initialization."""
        manager = IdempotencyManager(ttl_hours=12)
        assert manager.ttl_seconds == 12 * 3600
        assert manager.key_prefix == "idempotency:"

    def test_hash_request(self, mock_redis):
        """Test creating deterministic hash of request data."""
        manager = IdempotencyManager()
        data = {"b": 2, "a": 1}
        # Sorted keys: {"a": 1, "b": 2}
        expected_json = json.dumps(data, sort_keys=True)
        expected_hash = hashlib.sha256(expected_json.encode()).hexdigest()
        
        assert manager._hash_request(data) == expected_hash

    @pytest.mark.asyncio
    async def test_check_or_execute_new_request(self, mock_redis):
        """Test check_or_execute with a new request (cache miss)."""
        manager = IdempotencyManager()
        mock_redis.get.return_value = None
        
        operation = AsyncMock(return_value={"result": "success"})
        idempotency_key = "test-key"
        request_data = {"param": "value"}
        
        response, is_cached = await manager.check_or_execute(
            idempotency_key, request_data, operation
        )
        
        assert response == {"result": "success"}
        assert is_cached is False
        operation.assert_called_once()
        mock_redis.setex.assert_called_once()

    @pytest.mark.asyncio
    async def test_check_or_execute_cached_request(self, mock_redis):
        """Test check_or_execute with a cached request (cache hit)."""
        manager = IdempotencyManager()
        request_data = {"param": "value"}
        request_hash = manager._hash_request(request_data)
        
        cached_entry = {
            "request_hash": request_hash,
            "response": {"result": "cached_success"}
        }
        mock_redis.get.return_value = json.dumps(cached_entry)
        
        operation = AsyncMock()
        idempotency_key = "test-key"
        
        response, is_cached = await manager.check_or_execute(
            idempotency_key, request_data, operation
        )
        
        assert response == {"result": "cached_success"}
        assert is_cached is True
        operation.assert_not_called()

    @pytest.mark.asyncio
    async def test_check_or_execute_conflict(self, mock_redis):
        """Test check_or_execute with same key but different request."""
        manager = IdempotencyManager()
        
        cached_entry = {
            "request_hash": "different-hash",
            "response": {"result": "old_success"}
        }
        mock_redis.get.return_value = json.dumps(cached_entry)
        
        operation = AsyncMock()
        idempotency_key = "test-key"
        request_data = {"param": "new-value"}
        
        with pytest.raises(IdempotencyError, match="different request parameters"):
            await manager.check_or_execute(idempotency_key, request_data, operation)

    @pytest.mark.asyncio
    async def test_with_idempotency_convenience(self, mock_redis):
        """Test the with_idempotency convenience function."""
        mock_redis.get.return_value = None
        operation = AsyncMock(return_value="done")
        
        result, cached = await with_idempotency("key", {"a": 1}, operation)
        
        assert result == "done"
        assert cached is False

    @pytest.mark.asyncio
    async def test_get_entry(self, mock_redis):
        """Test retrieving raw entry."""
        manager = IdempotencyManager()
        mock_redis.get.return_value = json.dumps({"test": "data"})
        
        entry = await manager.get_entry("some-key")
        assert entry == {"test": "data"}

    @pytest.mark.asyncio
    async def test_delete_entry(self, mock_redis):
        """Test deleting an entry."""
        manager = IdempotencyManager()
        await manager.delete_entry("some-key")
        mock_redis.delete.assert_called_once_with("idempotency:some-key")

    def test_get_stats(self, mock_redis):
        """Test getting stats (simulating scan)."""
        manager = IdempotencyManager()
        mock_redis.scan.return_value = (0, ["key1", "key2"])
        
        stats = manager.get_stats()
        assert stats["active_keys"] == 2
        assert stats["enabled"] is True

"""Tests for idempotency.py (backend/domain/privacy/idempotency.py).

Idempotency layer for distributed request deduplication tests.
"""
import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from backend.domain.privacy.idempotency import (
    IdempotencyEntry,
    IdempotencyError,
    IdempotencyManager,
)


@pytest.mark.unit
def test_idempotency_entry_creation():
    """Test IdempotencyEntry dataclass creation."""
    entry = IdempotencyEntry(
        key="test-key-123",
        request_hash="abc123hash",
        response={"status": "success", "data": "test"},
        timestamp=datetime.utcnow(),
        status_code=200
    )
    
    assert entry.key == "test-key-123"
    assert entry.request_hash == "abc123hash"
    assert entry.status_code == 200


@pytest.mark.unit
def test_idempotency_entry_defaults():
    """Test IdempotencyEntry with default status code."""
    entry = IdempotencyEntry(
        key="test-key",
        request_hash="hash456",
        response=None,
        timestamp=datetime.utcnow()
    )
    
    assert entry.status_code == 200  # Default


@pytest.mark.unit
def test_idempotency_error_creation():
    """Test IdempotencyError exception."""
    error = IdempotencyError("Key already used with different request")
    assert str(error) == "Key already used with different request"


@pytest.mark.unit
def test_idempotency_manager_init_default_ttl():
    """Test IdempotencyManager with default TTL."""
    manager = IdempotencyManager()
    
    assert manager.ttl_seconds == 24 * 3600  # 24 hours default


@pytest.mark.unit
def test_hash_request_different_data():
    """Test _hash_request produces different hashes for different data."""
    manager = IdempotencyManager()
    
    hash1 = manager._hash_request({"a": 1, "b": 2})
    hash2 = manager._hash_request({"b": 2, "a": 1})  # Same data, different order
    hash3 = manager._hash_request({"a": 1, "b": 3})  # Different data
    
    assert hash1 == hash2  # Same data should produce same hash
    assert hash1 != hash3  # Different data should produce different hash


@pytest.mark.unit
@pytest.mark.asyncio
@patch('apps.backend.domain.privacy.idempotency.get_redis_client')
async def test_check_idempotency_new_key(mock_get_redis):
    """Test check_idempotency with new key."""
    mock_redis = MagicMock()
    mock_redis.get.return_value = None  # Key doesn't exist
    mock_get_redis.return_value = mock_redis
    
    manager = IdempotencyManager()
    
    result = await manager.check_idempotency(
        key="new-key",
        request_data={"action": "test"}
    )
    
    assert result is None  # New key, no previous response


@pytest.mark.unit
@pytest.mark.asyncio
@patch('apps.backend.domain.privacy.idempotency.get_redis_client')
async def test_store_response(mock_get_redis):
    """Test storing idempotency response."""
    mock_redis = MagicMock()
    mock_redis.setex.return_value = True
    mock_get_redis.return_value = mock_redis
    
    # Create manager AFTER patch is applied
    from apps.backend.domain.privacy.idempotency import IdempotencyManager as IDManager
    manager = IDManager()
    
    result = await manager.store_response(
        key="store-key",
        request_data={"test": "data"},
        response={"result": "success"},
        status_code=201
    )
    
    # Verify store was successful and setex was called
    assert result is True
    mock_redis.setex.assert_called_once()

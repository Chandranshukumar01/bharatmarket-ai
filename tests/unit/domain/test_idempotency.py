"""
Unit Tests: Idempotency Manager - Request Deduplication

Behavior-validating tests for distributed request deduplication.
Uses mock Redis client injected via constructor.
Expected coverage: 90-100%

BEHAVIORS COVERED:
- idempotency/hash_request_deterministic
- idempotency/check_or_execute_cached_response
- idempotency/check_or_execute_new_operation
- idempotency/key_reuse_different_request_error
- idempotency/store_and_retrieve_entry
- idempotency/delete_entry
- idempotency/stats_reporting
- idempotency/with_idempotency_wrapper
- idempotency/redis_unavailable_fails_open

STATUS: Active source of truth for idempotency testing
"""

import pytest
import asyncio
import json
import hashlib
from datetime import datetime, UTC
from typing import Dict, Any, Optional
from unittest.mock import MagicMock, patch

from apps.backend.domain.privacy.idempotency import (
    IdempotencyEntry,
    IdempotencyError,
    IdempotencyManager,
    with_idempotency,
)


class MockRedis:
    """Mock Redis client for testing."""

    def __init__(self):
        self.data: Dict[str, str] = {}
        self.ttl: Dict[str, int] = {}

    def get(self, key: str) -> Optional[str]:
        return self.data.get(key)

    def setex(self, key: str, seconds: int, value: str) -> bool:
        self.data[key] = value
        self.ttl[key] = seconds
        return True

    def delete(self, key: str) -> int:
        if key in self.data:
            del self.data[key]
            return 1
        return 0

    def scan(self, cursor: int, match: str, count: int) -> tuple:
        keys = [k for k in self.data.keys() if k.startswith(match.replace("*", ""))]
        return 0, keys  # Return all at once for simplicity


class TestIdempotencyEntry:
    """
    TEST ID: IDEMP_001-003
    BEHAVIOR: Idempotency entry dataclass
    """

    def test_entry_creation(self):
        """
        BEHAVIOR_ID: IDEMP_024
        BEHAVIOR: BEHAVIOR_ID: IDEMP_001
        """
        entry = IdempotencyEntry(
            key="test-key",
            request_hash="abc123",
            response={"status": "success"},
            timestamp=datetime.now(UTC),
            status_code=201,
        )

        assert entry.key == "test-key"
        assert entry.request_hash == "abc123"
        assert entry.response == {"status": "success"}
        assert entry.status_code == 201

    def test_entry_defaults(self):
        """
        BEHAVIOR_ID: IDEMP_025
        BEHAVIOR: BEHAVIOR_ID: IDEMP_002
        """
        entry = IdempotencyEntry(
            key="test-key",
            request_hash="abc123",
            response={},
            timestamp=datetime.now(UTC),
        )

        assert entry.status_code == 200


class TestHashRequest:
    """
    TEST ID: IDEMP_004-007
    BEHAVIOR: Request hashing is deterministic
    """

    def test_hash_is_deterministic(self):
        """
        BEHAVIOR_ID: IDEMP_026
        BEHAVIOR: BEHAVIOR_ID: IDEMP_003
        """
        manager = IdempotencyManager()
        data1 = {"user_id": "123", "amount": 100}
        data2 = {"user_id": "123", "amount": 100}

        hash1 = manager._hash_request(data1)
        hash2 = manager._hash_request(data2)

        assert hash1 == hash2

    def test_hash_different_data(self):
        """
        BEHAVIOR_ID: IDEMP_027
        BEHAVIOR: BEHAVIOR_ID: IDEMP_004
        """
        manager = IdempotencyManager()

        hash1 = manager._hash_request({"a": 1})
        hash2 = manager._hash_request({"a": 2})

        assert hash1 != hash2

    def test_hash_order_independence(self):
        """
        BEHAVIOR_ID: IDEMP_028
        BEHAVIOR: BEHAVIOR_ID: IDEMP_005
        """
        manager = IdempotencyManager()

        hash1 = manager._hash_request({"a": 1, "b": 2})
        hash2 = manager._hash_request({"b": 2, "a": 1})

        assert hash1 == hash2

    def test_hash_is_sha256(self):
        """
        BEHAVIOR_ID: IDEMP_029
        BEHAVIOR: BEHAVIOR_ID: IDEMP_006
        """
        manager = IdempotencyManager()
        data = {"test": "value"}

        actual_hash = manager._hash_request(data)
        expected_hash = hashlib.sha256(
            json.dumps(data, sort_keys=True, default=str).encode()
        ).hexdigest()

        assert actual_hash == expected_hash


class TestMakeKey:
    """
    TEST ID: IDEMP_008-009
    BEHAVIOR: Key prefixing for Redis
    """

    def test_key_prefix_added(self):
        """
        BEHAVIOR_ID: IDEMP_030
        BEHAVIOR: BEHAVIOR_ID: IDEMP_007
        """
        manager = IdempotencyManager()

        key = manager._make_key("my-key")

        assert key == "idempotency:my-key"

    def test_key_unique_per_input(self):
        """
        BEHAVIOR_ID: IDEMP_031
        BEHAVIOR: BEHAVIOR_ID: IDEMP_008
        """
        manager = IdempotencyManager()

        key1 = manager._make_key("key-1")
        key2 = manager._make_key("key-2")

        assert key1 != key2


class TestSerializeDeserialize:
    """
    TEST ID: IDEMP_010-013
    BEHAVIOR: Entry serialization roundtrip
    """

    def test_serialize_deserialize_roundtrip(self):
        """
        BEHAVIOR_ID: IDEMP_032
        BEHAVIOR: BEHAVIOR_ID: IDEMP_009
        """
        manager = IdempotencyManager()
        entry = IdempotencyEntry(
            key="test",
            request_hash="hash",
            response={"data": "value"},
            timestamp=datetime.now(UTC),
            status_code=201,
        )

        serialized = manager._serialize_entry(entry)
        deserialized = manager._deserialize_entry(serialized)

        assert deserialized.key == entry.key
        assert deserialized.request_hash == entry.request_hash
        assert deserialized.response == entry.response
        assert deserialized.status_code == entry.status_code

    def test_serialize_produces_json(self):
        """
        BEHAVIOR_ID: IDEMP_033
        BEHAVIOR: BEHAVIOR_ID: IDEMP_010
        """
        manager = IdempotencyManager()
        entry = IdempotencyEntry(
            key="test",
            request_hash="hash",
            response={"data": "value"},
            timestamp=datetime.now(UTC),
        )

        serialized = manager._serialize_entry(entry)
        data = json.loads(serialized)

        assert data["key"] == "test"
        assert data["request_hash"] == "hash"
        assert "timestamp" in data

    def test_deserialize_with_string_timestamp(self):
        """
        BEHAVIOR_ID: IDEMP_034
        BEHAVIOR: BEHAVIOR_ID: IDEMP_011
        """
        manager = IdempotencyManager()

        json_data = json.dumps({
            "key": "test",
            "request_hash": "hash",
            "response": {},
            "timestamp": "2024-01-15T10:30:00+00:00",
            "status_code": 200,
        })

        entry = manager._deserialize_entry(json_data)

        assert isinstance(entry.timestamp, datetime)
        assert entry.timestamp.year == 2024


class TestCheckIdempotency:
    """
    TEST ID: IDEMP_014-019
    BEHAVIOR: Check for existing idempotency entries
    """

    @pytest.fixture
    def manager_with_mock(self):
        """Fixture: Manager with mock Redis."""
        manager = IdempotencyManager()
        manager.redis = MockRedis()
        return manager

    @pytest.mark.asyncio
    async def test_no_key_returns_none(self, manager_with_mock):
        """
        BEHAVIOR: Non-existent key returns (False, None).
        """
        result = await manager_with_mock.check_idempotency(
            "new-key", {"data": "test"}
        )

        assert result == (False, None)

    @pytest.mark.asyncio
    async def test_existing_key_same_request_returns_response(self, manager_with_mock):
        """
        BEHAVIOR: Same key+request returns cached response.
        """
        request_data = {"user_id": "123", "action": "pay"}

        # Store first
        await manager_with_mock.store_response(
            "my-key", request_data, {"status": "success", "id": "txn-1"}
        )

        # Check same key+request
        cached, response = await manager_with_mock.check_idempotency("my-key", request_data)

        assert cached is True
        assert response == {"status": "success", "id": "txn-1"}

    @pytest.mark.asyncio
    async def test_same_key_different_request_raises_error(self, manager_with_mock):
        """
        BEHAVIOR: Same key+different request raises IdempotencyError.
        """
        # Store with first request
        await manager_with_mock.store_response(
            "my-key", {"amount": 100}, {"status": "success"}
        )

        # Check with different request
        with pytest.raises(IdempotencyError, match="different request"):
            await manager_with_mock.check_idempotency(
                "my-key", {"amount": 200}  # Different amount
            )

    @pytest.mark.asyncio
    async def test_empty_key_returns_none(self, manager_with_mock):
        """
        BEHAVIOR: Empty key returns (False, None) (no idempotency).
        """
        result = await manager_with_mock.check_idempotency("", {"data": "test"})

        assert result == (False, None)

    @pytest.mark.asyncio
    async def test_no_redis_returns_none(self):
        """
        BEHAVIOR: No Redis returns (False, None) (graceful degradation).
        """
        manager = IdempotencyManager()
        manager.redis = None

        result = await manager.check_idempotency("key", {"data": "test"})

        assert result == (False, None)


class TestStoreResponse:
    """
    TEST ID: IDEMP_020-024
    BEHAVIOR: Store idempotency responses
    """

    @pytest.fixture
    def manager_with_mock(self):
        """Fixture: Manager with mock Redis."""
        manager = IdempotencyManager()
        manager.redis = MockRedis()
        return manager

    @pytest.mark.asyncio
    async def test_store_creates_entry(self, manager_with_mock):
        """
        BEHAVIOR: Store creates retrievable entry.
        """
        request_data = {"user_id": "123"}
        response = {"status": "success", "id": "txn-1"}

        result = await manager_with_mock.store_response(
            "store-key", request_data, response, 201
        )

        assert result is True

        # Verify stored
        entry = await manager_with_mock.get_entry("store-key")
        assert entry is not None
        assert entry["response"] == response
        assert entry["status_code"] == 201

    @pytest.mark.asyncio
    async def test_store_without_key_returns_false(self, manager_with_mock):
        """
        BEHAVIOR: Empty key returns False.
        """
        result = await manager_with_mock.store_response(
            "", {"data": "test"}, {"status": "ok"}
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_store_no_redis_returns_false(self):
        """
        BEHAVIOR: No Redis returns False (graceful degradation).
        """
        manager = IdempotencyManager()
        manager.redis = None

        result = await manager.store_response(
            "key", {"data": "test"}, {"status": "ok"}
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_store_sets_ttl(self, manager_with_mock):
        """
        BEHAVIOR: Entry stored with TTL.
        """
        manager_with_mock.ttl_seconds = 3600  # 1 hour

        await manager_with_mock.store_response(
            "ttl-key", {"data": "test"}, {"status": "ok"}
        )

        redis_key = manager_with_mock._make_key("ttl-key")
        assert manager_with_mock.redis.ttl.get(redis_key) == 3600


class TestCheckOrExecute:
    """
    TEST ID: IDEMP_025-031
    BEHAVIOR: Main idempotency workflow
    """

    @pytest.fixture
    def manager_with_mock(self):
        """Fixture: Manager with mock Redis."""
        manager = IdempotencyManager()
        manager.redis = MockRedis()
        return manager

    @pytest.mark.asyncio
    async def test_cache_miss_executes_operation(self, manager_with_mock):
        """
        BEHAVIOR: New key executes operation.
        """
        call_count = 0

        async def operation():
            nonlocal call_count
            call_count += 1
            return {"status": "created", "id": "new"}

        result, is_cached = await manager_with_mock.check_or_execute(
            "new-key", {"data": "test"}, operation
        )

        assert call_count == 1
        assert result == {"status": "created", "id": "new"}
        assert is_cached is False

    @pytest.mark.asyncio
    async def test_cache_hit_returns_stored_response(self, manager_with_mock):
        """
        BEHAVIOR: Existing key returns cached response.
        """
        # First call
        async def operation1():
            return {"status": "created", "id": "first"}

        result1, cached1 = await manager_with_mock.check_or_execute(
            "cached-key", {"amount": 100}, operation1
        )
        assert cached1 is False

        # Second call with same key+request
        call_count = 0

        async def operation2():
            nonlocal call_count
            call_count += 1
            return {"status": "created", "id": "second"}

        result2, cached2 = await manager_with_mock.check_or_execute(
            "cached-key", {"amount": 100}, operation2
        )

        # Operation2 should not have been called
        assert call_count == 0
        assert cached2 is True
        assert result2 == {"status": "created", "id": "first"}

    @pytest.mark.asyncio
    async def test_key_reuse_different_request_raises(self, manager_with_mock):
        """
        BEHAVIOR: Key reuse with different request raises error.
        """
        # First call
        async def operation1():
            return {"status": "ok"}

        await manager_with_mock.check_or_execute(
            "reuse-key", {"amount": 100}, operation1
        )

        # Second call with same key but different request
        async def operation2():
            return {"status": "ok"}

        with pytest.raises(IdempotencyError, match="different request"):
            await manager_with_mock.check_or_execute(
                "reuse-key", {"amount": 200}, operation2  # Different amount
            )

    @pytest.mark.asyncio
    async def test_no_key_executes_without_storing(self, manager_with_mock):
        """
        BEHAVIOR: No idempotency key executes without caching.
        """
        call_count = 0

        async def operation():
            nonlocal call_count
            call_count += 1
            return {"status": "ok"}

        result, is_cached = await manager_with_mock.check_or_execute(
            "", {"data": "test"}, operation
        )

        assert call_count == 1
        assert is_cached is False

    @pytest.mark.asyncio
    async def test_no_redis_executes_without_caching(self):
        """
        BEHAVIOR: No Redis executes without caching (fail open).
        """
        manager = IdempotencyManager()
        manager.redis = None

        call_count = 0

        async def operation():
            nonlocal call_count
            call_count += 1
            return {"status": "ok"}

        result, is_cached = await manager.check_or_execute(
            "key", {"data": "test"}, operation
        )

        assert call_count == 1
        assert is_cached is False

    @pytest.mark.asyncio
    async def test_operation_exception_not_stored(self, manager_with_mock):
        """
        BEHAVIOR: Failed operations not cached.
        """
        async def failing_operation():
            raise ValueError("Operation failed!")

        with pytest.raises(ValueError, match="Operation failed"):
            await manager_with_mock.check_or_execute(
                "fail-key", {"data": "test"}, failing_operation
            )

        # Should not have stored anything
        entry = await manager_with_mock.get_entry("fail-key")
        assert entry is None


class TestGetEntry:
    """
    TEST ID: IDEMP_032-034
    BEHAVIOR: Retrieve idempotency entries
    """

    @pytest.fixture
    def manager_with_mock(self):
        """Fixture: Manager with mock Redis."""
        manager = IdempotencyManager()
        manager.redis = MockRedis()
        return manager

    @pytest.mark.asyncio
    async def test_get_existing_entry(self, manager_with_mock):
        """
        BEHAVIOR: Returns stored entry data.
        """
        await manager_with_mock.store_response(
            "get-key", {"data": "test"}, {"status": "ok"}
        )

        entry = await manager_with_mock.get_entry("get-key")

        assert entry is not None
        assert entry["key"] == "get-key"
        assert entry["response"] == {"status": "ok"}

    @pytest.mark.asyncio
    async def test_get_nonexistent_entry(self, manager_with_mock):
        """
        BEHAVIOR: Returns None for missing entry.
        """
        entry = await manager_with_mock.get_entry("missing-key")

        assert entry is None

    @pytest.mark.asyncio
    async def test_get_no_redis_returns_none(self):
        """
        BEHAVIOR: No Redis returns None.
        """
        manager = IdempotencyManager()
        manager.redis = None

        entry = await manager.get_entry("key")

        assert entry is None


class TestDeleteEntry:
    """
    TEST ID: IDEMP_035-037
    BEHAVIOR: Delete idempotency entries
    """

    @pytest.fixture
    def manager_with_mock(self):
        """Fixture: Manager with mock Redis."""
        manager = IdempotencyManager()
        manager.redis = MockRedis()
        return manager

    @pytest.mark.asyncio
    async def test_delete_existing_entry(self, manager_with_mock):
        """
        BEHAVIOR: Returns True and removes entry.
        """
        await manager_with_mock.store_response(
            "del-key", {"data": "test"}, {"status": "ok"}
        )

        result = await manager_with_mock.delete_entry("del-key")

        assert result is True
        assert await manager_with_mock.get_entry("del-key") is None

    @pytest.mark.asyncio
    async def test_delete_nonexistent_entry(self, manager_with_mock):
        """
        BEHAVIOR: Returns True when Redis available (deletion is idempotent).
        """
        result = await manager_with_mock.delete_entry("missing-key")

        assert result is True  # Returns True as long as Redis call succeeds

    @pytest.mark.asyncio
    async def test_delete_no_redis_returns_false(self):
        """
        BEHAVIOR: No Redis returns False.
        """
        manager = IdempotencyManager()
        manager.redis = None

        result = await manager.delete_entry("key")

        assert result is False


class TestGetStats:
    """
    TEST ID: IDEMP_038-041
    BEHAVIOR: Idempotency statistics
    """

    @pytest.fixture
    def manager_with_mock(self):
        """Fixture: Manager with mock Redis."""
        manager = IdempotencyManager()
        manager.redis = MockRedis()
        manager.ttl_seconds = 3600
        return manager

    def test_stats_enabled(self, manager_with_mock):
        """
        BEHAVIOR_ID: IDEMP_035
        BEHAVIOR: BEHAVIOR_ID: IDEMP_012
        """
        # Store some entries
        import asyncio
        asyncio.run(manager_with_mock.store_response(
            "stat-key-1", {"data": "a"}, {"status": "ok"}
        ))
        asyncio.run(manager_with_mock.store_response(
            "stat-key-2", {"data": "b"}, {"status": "ok"}
        ))

        stats = asyncio.run(manager_with_mock.get_stats())

        assert stats["enabled"] is True
        assert stats["active_keys"] == 2
        assert stats["ttl_hours"] == 1.0

    def test_stats_no_redis(self):
        """
        BEHAVIOR_ID: IDEMP_036
        BEHAVIOR: BEHAVIOR_ID: IDEMP_013
        """
        manager = IdempotencyManager()
        manager.redis = None

        stats = asyncio.run(manager.get_stats())

        assert stats["enabled"] is False


class TestWithIdempotency:
    """
    TEST ID: IDEMP_042-044
    BEHAVIOR: Convenience wrapper function
    """

    @pytest.fixture
    def manager_with_mock(self):
        """Fixture: Manager with mock Redis."""
        manager = IdempotencyManager()
        manager.redis = MockRedis()
        # Replace global instance for test
        import apps.backend.domain.privacy.idempotency as idem_module
        idem_module.idempotency_manager = manager
        return manager

    @pytest.mark.asyncio
    async def test_wrapper_no_key_executes(self, manager_with_mock):
        """
        BEHAVIOR: No key executes without caching.
        """
        call_count = 0

        async def operation():
            nonlocal call_count
            call_count += 1
            return {"status": "ok"}

        result, is_cached = await with_idempotency(
            None, {"data": "test"}, operation
        )

        assert call_count == 1
        assert is_cached is False

    @pytest.mark.asyncio
    async def test_wrapper_with_key_uses_idempotency(self, manager_with_mock):
        """
        BEHAVIOR: With key uses idempotency manager.
        """
        call_count = 0

        async def operation():
            nonlocal call_count
            call_count += 1
            return {"status": "created"}

        # First call
        result1, cached1 = await with_idempotency(
            "wrapper-key", {"amount": 100}, operation
        )
        assert cached1 is False

        # Second call
        result2, cached2 = await with_idempotency(
            "wrapper-key", {"amount": 100}, operation
        )
        assert cached2 is True
        assert call_count == 1


class TestEdgeCases:
    """
    TEST ID: IDEMP_045-048
    BEHAVIOR: Edge cases and boundary conditions
    """

    @pytest.fixture
    def manager_with_mock(self):
        """Fixture: Manager with mock Redis."""
        manager = IdempotencyManager()
        manager.redis = MockRedis()
        return manager

    @pytest.mark.asyncio
    async def test_empty_request_data(self, manager_with_mock):
        """
        BEHAVIOR: Empty request data handled.
        """
        async def operation():
            return {"status": "ok"}

        result, is_cached = await manager_with_mock.check_or_execute(
            "empty-key", {}, operation
        )

        assert result == {"status": "ok"}

    @pytest.mark.asyncio
    async def test_large_request_data(self, manager_with_mock):
        """
        BEHAVIOR: Large request data hashed correctly.
        """
        large_data = {"item_" + str(i): "value" for i in range(1000)}

        async def operation():
            return {"status": "ok"}

        result, _ = await manager_with_mock.check_or_execute(
            "large-key", large_data, operation
        )

        assert result == {"status": "ok"}

    @pytest.mark.asyncio
    async def test_unicode_in_request_and_response(self, manager_with_mock):
        """
        BEHAVIOR: Unicode data handled correctly.
        """
        unicode_data = {"name": "测试", "emoji": "🎉"}

        async def operation():
            return {"message": "成功 🎊"}

        result, _ = await manager_with_mock.check_or_execute(
            "unicode-key", unicode_data, operation
        )

        assert result["message"] == "成功 🎊"

    @pytest.mark.asyncio
    async def test_nested_request_data(self, manager_with_mock):
        """
        BEHAVIOR: Nested objects handled.
        """
        nested_data = {
            "user": {"id": "123", "profile": {"name": "Test"}},
            "items": [{"id": 1}, {"id": 2}],
        }

        async def operation():
            return {"status": "ok"}

        result, _ = await manager_with_mock.check_or_execute(
            "nested-key", nested_data, operation
        )

        assert result == {"status": "ok"}


# --- MERGED FROM test_idempotency_comprehensive.py ---

"""Risk-based comprehensive tests for Idempotency Manager.

Risk Score: 0.84 (Distributed request deduplication)
Focus: Key hashing, request matching, TTL, collision detection
"""

import pytest
import hashlib
import json
from datetime import datetime, UTC, timedelta
from unittest.mock import patch, AsyncMock, MagicMock
from hypothesis import given, settings
import hypothesis.strategies as st
from apps.backend.domain.privacy.idempotency import (
    IdempotencyManager,
    IdempotencyEntry,
    IdempotencyError,
)


# ============================================================================
# A. REQUEST HASHING (CRITICAL)
# ============================================================================

class TestRequestHashing:
    """CRITICAL: Request hashing must be deterministic."""

    def test_hash_is_deterministic_extended(self):
        """
        BEHAVIOR_ID: IDEMP_037
        BEHAVIOR: BEHAVIOR_ID: IDEMP_014
        """
        manager = IdempotencyManager()

        request = {"user_id": "123", "amount": 100, "action": "pay"}
        hash1 = manager._hash_request(request)
        hash2 = manager._hash_request(request)

        assert hash1 == hash2
        assert len(hash1) == 64  # SHA-256 hex

    def test_different_requests_different_hashes(self):
        """
        BEHAVIOR_ID: IDEMP_038
        BEHAVIOR: BEHAVIOR_ID: IDEMP_015
        """
        manager = IdempotencyManager()
        
        request1 = {"user_id": "123", "amount": 100}
        request2 = {"user_id": "123", "amount": 200}
        
        hash1 = manager._hash_request(request1)
        hash2 = manager._hash_request(request2)
        
        assert hash1 != hash2

    def test_key_order_invariant(self):
        """
        BEHAVIOR_ID: IDEMP_039
        BEHAVIOR: BEHAVIOR_ID: IDEMP_016
        """
        manager = IdempotencyManager()
        
        request1 = {"a": 1, "b": 2}
        request2 = {"b": 2, "a": 1}
        
        hash1 = manager._hash_request(request1)
        hash2 = manager._hash_request(request2)
        
        assert hash1 == hash2

    def test_uses_sha256(self):
        """
        BEHAVIOR_ID: IDEMP_040
        BEHAVIOR: BEHAVIOR_ID: IDEMP_017
        """
        manager = IdempotencyManager()
        
        request = {"test": "data"}
        expected = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
        
        result = manager._hash_request(request)
        
        assert result == expected


# ============================================================================
# B. IDEMPOTENCY KEY CHECKING (CRITICAL)
# ============================================================================

class TestIdempotencyChecking:
    """CRITICAL: Must handle idempotency key collisions correctly."""

    @pytest.mark.asyncio
    async def test_returns_cached_response_for_same_request(self):
        """CRITICAL: Same key + same request = return cached response."""
        manager = IdempotencyManager()
        
        mock_redis = MagicMock()
        mock_redis.get = AsyncMock(return_value=json.dumps({
            "key": "test-key",
            "request_hash": manager._hash_request({"amount": 100}),
            "response": {"status": "success", "id": 123},
            "timestamp": datetime.now(UTC).isoformat(),
            "status_code": 200,
        }))
        manager.redis = mock_redis
        
        cached, response = await manager.check_idempotency(
            "test-key", {"amount": 100}
        )
        
        assert cached is True
        assert response == {"status": "success", "id": 123}

    @pytest.mark.asyncio
    async def test_raises_error_for_different_request(self):
        """CRITICAL: Same key + different request = error (409)."""
        manager = IdempotencyManager()
        
        mock_redis = MagicMock()
        # Cached request was for amount 100, new request is for amount 200
        mock_redis.get = AsyncMock(return_value=json.dumps({
            "key": "test-key",
            "request_hash": manager._hash_request({"amount": 100}),
            "response": {"status": "success"},
            "timestamp": datetime.now(UTC).isoformat(),
            "status_code": 200,
        }))
        manager.redis = mock_redis
        
        with pytest.raises(IdempotencyError):
            await manager.check_idempotency("test-key", {"amount": 200})

    @pytest.mark.asyncio
    async def test_returns_false_for_new_key(self):
        """HIGH: New key = no cached response."""
        manager = IdempotencyManager()
        
        mock_redis = MagicMock()
        mock_redis.get = AsyncMock(return_value=None)
        manager.redis = mock_redis
        
        cached, response = await manager.check_idempotency(
            "new-key", {"amount": 100}
        )
        
        assert cached is False
        assert response is None


# ============================================================================
# C. STORING RESPONSES
# ============================================================================

class TestStoringResponses:
    """HIGH: Must store responses with TTL."""

    @pytest.mark.asyncio
    async def test_stores_response_with_ttl(self):
        """CRITICAL: Must store response with TTL."""
        manager = IdempotencyManager(ttl_hours=24)
        
        mock_redis = MagicMock()
        mock_redis.setex = AsyncMock()
        manager.redis = mock_redis
        
        await manager.store_response(
            "test-key",
            {"amount": 100},
            {"status": "success", "id": 123},
            200,
        )
        
        mock_redis.setex.assert_called_once()
        call_args = mock_redis.setex.call_args
        assert call_args.kwargs.get("ex") == 86400 or call_args[0][1] == 86400  # 24 hours

    @pytest.mark.asyncio
    async def test_stores_correct_entry_format(self):
        """HIGH: Must store entry in correct format."""
        manager = IdempotencyManager()
        
        mock_redis = MagicMock()
        mock_redis.setex = AsyncMock()
        manager.redis = mock_redis
        
        await manager.store_response(
            "test-key",
            {"amount": 100},
            {"status": "success"},
            201,
        )
        
        call_args = mock_redis.setex.call_args
        stored_data = json.loads(call_args.kwargs.get("value") or call_args[0][2])
        
        assert stored_data["key"] == "test-key"
        assert "request_hash" in stored_data
        assert stored_data["response"] == {"status": "success"}
        assert stored_data["status_code"] == 201


# ============================================================================
# D. SERIALIZATION/DESERIALIZATION
# ============================================================================

class TestSerialization:
    """HIGH: Entry serialization must be correct."""

    def test_serialize_entry(self):
        """
        BEHAVIOR_ID: IDEMP_041
        BEHAVIOR: BEHAVIOR_ID: IDEMP_018
        """
        manager = IdempotencyManager()
        
        entry = IdempotencyEntry(
            key="test-key",
            request_hash="abc123",
            response={"status": "success"},
            timestamp=datetime.now(UTC),
            status_code=200,
        )
        
        serialized = manager._serialize_entry(entry)
        
        data = json.loads(serialized)
        assert data["key"] == "test-key"
        assert data["request_hash"] == "abc123"

    def test_deserialize_entry(self):
        """
        BEHAVIOR_ID: IDEMP_042
        BEHAVIOR: BEHAVIOR_ID: IDEMP_019
        """
        manager = IdempotencyManager()
        
        json_data = json.dumps({
            "key": "test-key",
            "request_hash": "abc123",
            "response": {"status": "success"},
            "timestamp": datetime.now(UTC).isoformat(),
            "status_code": 200,
        })
        
        entry = manager._deserialize_entry(json_data)
        
        assert entry.key == "test-key"
        assert entry.request_hash == "abc123"
        assert isinstance(entry.timestamp, datetime)


# ============================================================================
# E. TTL CONFIGURATION
# ============================================================================

class TestTTLConfiguration:
    """HIGH: TTL must be configurable."""

    def test_default_ttl_24_hours(self):
        """
        BEHAVIOR_ID: IDEMP_043
        BEHAVIOR: BEHAVIOR_ID: IDEMP_020
        """
        manager = IdempotencyManager()
        
        assert manager.ttl_seconds == 86400

    def test_custom_ttl(self):
        """
        BEHAVIOR_ID: IDEMP_044
        BEHAVIOR: BEHAVIOR_ID: IDEMP_021
        """
        manager = IdempotencyManager(ttl_hours=48)
        
        assert manager.ttl_seconds == 172800  # 48 hours


# ============================================================================
# F. KEY PREFIXING
# ============================================================================

class TestKeyPrefixing:
    """HIGH: Redis keys must be prefixed."""

    def test_key_prefixing(self):
        """
        BEHAVIOR_ID: IDEMP_045
        BEHAVIOR: BEHAVIOR_ID: IDEMP_022
        """
        manager = IdempotencyManager()
        
        redis_key = manager._make_key("user-key")
        
        assert redis_key == "idempotency:user-key"
        assert redis_key.startswith(manager.key_prefix)


# ============================================================================
# G. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    def test_idempotency_error_is_exception(self):
        """
        BEHAVIOR_ID: IDEMP_046
        BEHAVIOR: BEHAVIOR_ID: IDEMP_023
        """
        assert issubclass(IdempotencyError, Exception)

    @pytest.mark.asyncio
    async def test_check_idempotency_returns_tuple(self):
        """CRITICAL: check_idempotency must return (bool, Any)."""
        manager = IdempotencyManager()
        
        mock_redis = MagicMock()
        mock_redis.get = AsyncMock(return_value=None)
        manager.redis = mock_redis
        
        result = await manager.check_idempotency("key", {})
        
        assert isinstance(result, tuple)
        assert len(result) == 2
        assert isinstance(result[0], bool)

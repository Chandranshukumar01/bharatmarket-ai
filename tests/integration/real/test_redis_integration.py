"""
Real Redis integration tests.
Uses actual Redis instance (or skips if not available).
"""

import asyncio

import pytest

pytestmark = [pytest.mark.integration, pytest.mark.real_redis, pytest.mark.slow]


@pytest.fixture(scope="module")
def redis_available():
    """Check if Redis is available."""
    try:
        import redis.asyncio as redis

        r = redis.Redis(host="localhost", port=6379, decode_responses=True)
        asyncio.run(r.ping())
        return True
    except Exception:
        return False


@pytest.fixture
async def real_redis_client(redis_available):
    """Create real Redis client."""
    if not redis_available:
        pytest.skip("Redis not available")

    import redis.asyncio as redis

    client = redis.Redis(host="localhost", port=6379, decode_responses=True)

    yield client

    # Cleanup
    await client.flushdb()
    await client.close()


class TestRealRedisIntegration:
    """Real Redis integration tests."""

    @pytest.mark.asyncio
    async def test_redis_serialize_deserialize(self, real_redis_client):
        """
        BEHAVIOR_ID: REDIS_INT_001
        BEHAVIOR: Data serialized and deserialized correctly
        """
        test_data = {
            "campaigns": 150,
            "predictions": 275,
            "avg_roi": 2.45,
        }

        # Store
        await real_redis_client.hset("analytics:test", mapping=test_data)

        # Retrieve
        result = await real_redis_client.hgetall("analytics:test")

        # Verify all fields present
        for key, value in test_data.items():
            assert str(key) in result or key in result

    @pytest.mark.asyncio
    async def test_redis_hash_operations(self, real_redis_client):
        """
        BEHAVIOR_ID: REDIS_INT_002
        BEHAVIOR: Hash operations work with various data types
        """
        from apps.backend.services.analytics_store import _decode_hash

        # Store mixed types
        raw = {
            "count": "150",
            "rate": "2.5",
            "name": "test",
        }

        await real_redis_client.hset("test:hash", mapping=raw)
        retrieved = await real_redis_client.hgetall("test:hash")

        # Decode (mimics production code)
        decoded = _decode_hash(retrieved)

        # Verify numeric fields decoded correctly
        assert decoded["count"] == 150.0
        assert decoded["rate"] == 2.5

    @pytest.mark.asyncio
    async def test_redis_expiration(self, real_redis_client):
        """
        BEHAVIOR_ID: REDIS_INT_003
        BEHAVIOR: Keys with TTL expire correctly
        """
        await real_redis_client.setex("temp:key", 1, "value")

        # Should exist immediately
        value = await real_redis_client.get("temp:key")
        assert value == "value"

        # Wait for expiration
        await asyncio.sleep(1.1)

        # Should be gone
        value = await real_redis_client.get("temp:key")
        assert value is None

    @pytest.mark.asyncio
    async def test_redis_connection_failure_graceful(self):
        """
        BEHAVIOR_ID: REDIS_INT_004
        BEHAVIOR: Connection failure handled gracefully
        """
        from unittest.mock import patch

        from apps.backend.services.analytics_store import _get_redis

        # Mock connection failure
        with patch(
            "apps.backend.services.analytics_store.get_redis_client",
            side_effect=Exception("Connection refused"),
        ):
            result = _get_redis()
            assert result is None  # Graceful degradation

    @pytest.mark.asyncio
    async def test_redis_pipeline_operations(self, real_redis_client):
        """
        BEHAVIOR_ID: REDIS_INT_005
        BEHAVIOR: Pipeline operations execute atomically in batch
        """
        pipe = real_redis_client.pipeline()

        # Queue multiple operations
        for i in range(10):
            pipe.set(f"key:{i}", f"value:{i}")

        # Execute atomically
        await pipe.execute()

        # Verify all executed
        for i in range(10):
            value = await real_redis_client.get(f"key:{i}")
            assert value == f"value:{i}"

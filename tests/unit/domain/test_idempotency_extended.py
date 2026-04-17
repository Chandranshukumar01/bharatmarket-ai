import pytest
import json
from unittest.mock import MagicMock, patch, AsyncMock
from apps.backend.domain.privacy.idempotency import IdempotencyManager, IdempotencyError, IdempotencyEntry
from datetime import datetime

@pytest.mark.asyncio
class TestIdempotencyIndustrial:
    """Industrial unit tests for IdempotencyManager."""

    @patch("apps.backend.domain.privacy.idempotency.get_redis_client")
    async def test_request_deduplication_consistent(self, mock_get_redis):
        """Verify that identical requests return cached responses."""
        # 1. Setup mock Redis
        mock_redis = MagicMock()
        mock_get_redis.return_value = mock_redis
        
        manager = IdempotencyManager()
        key = "test-key-123"
        payload = {"action": "charge", "amount": 100}
        
        # 2. Simulate cache HIT
        entry = {
            "key": key,
            "request_hash": manager._hash_request(payload),
            "response": {"status": "success"},
            "timestamp": datetime.utcnow().isoformat()
        }
        mock_redis.get.return_value = json.dumps(entry)
        
        # 3. Check
        result = await manager.check_idempotency(key, payload)
        assert result == {"status": "success"}
        mock_redis.get.assert_called_once()

    @patch("apps.backend.domain.privacy.idempotency.get_redis_client")
    async def test_key_collision_error(self, mock_get_redis):
        """Verify error is raised if key is reused with different payload (Stripe Pattern)."""
        mock_redis = MagicMock()
        mock_get_redis.return_value = mock_redis
        
        manager = IdempotencyManager()
        key = "shared-key"
        
        # Stored payload
        entry = {
            "key": key,
            "request_hash": "original_hash",
            "response": {},
            "timestamp": datetime.utcnow().isoformat()
        }
        mock_redis.get.return_value = json.dumps(entry)
        
        # New payload (different hash)
        new_payload = {"different": "data"}
        
        with pytest.raises(IdempotencyError, match="Key reused with different request"):
            await manager.check_idempotency(key, new_payload)

    @patch("apps.backend.domain.privacy.idempotency.get_redis_client")
    async def test_execute_on_miss(self, mock_get_redis):
        """Verify operation is executed and stored on cache miss."""
        mock_redis = MagicMock()
        mock_get_redis.return_value = mock_redis
        mock_redis.get.return_value = None
        
        manager = IdempotencyManager()
        key = "miss-key"
        payload = {"data": "val"}
        
        # Operation mock
        operation = AsyncMock(return_value={"processed": True})
        
        # 1. Execute
        response, is_cached = await manager.check_or_execute(key, payload, operation)
        
        # 2. Assertions
        assert response == {"processed": True}
        assert is_cached is False
        operation.assert_awaited_once()
        mock_redis.setex.assert_called_once() # Verify it was stored

    @patch("apps.backend.domain.privacy.idempotency.get_redis_client")
    async def test_fail_open_on_redis_error(self, mock_get_redis):
        """Standard 2026 Resilience: Don't block the user if Redis is down."""
        mock_redis = MagicMock()
        mock_get_redis.return_value = mock_redis
        mock_redis.get.side_effect = Exception("Redis Down")
        
        manager = IdempotencyManager()
        operation = AsyncMock(return_value="fallback_success")
        
        # This should NOT raise Exception
        response, is_cached = await manager.check_or_execute("key", {"d": 1}, operation)
        
        assert response == "fallback_success"
        assert is_cached is False
        operation.assert_awaited_once()

    async def test_stats_reporting(self):
        """Verify manager can report its own health/stats."""
        with patch("apps.backend.domain.privacy.idempotency.get_redis_client") as mock_get:
            mock_redis = MagicMock()
            mock_get.return_value = mock_redis
            mock_redis.scan.return_value = (0, ["key1", "key2"])
            
            manager = IdempotencyManager()
            stats = manager.get_stats()
            
            assert stats["enabled"] is True
            assert stats["active_keys"] == 2

"""Idempotency layer for distributed request deduplication.

2026 Industry Standard (Based on Stripe Engineering):
- Idempotency keys prevent duplicate charges/assignments/writes
- Store key -> (request_hash, response, timestamp) mapping
- 24-hour TTL on keys (configurable)
- Reject requests with same key but different parameters
"""

import hashlib
import json
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Callable, Dict, Optional

from backend.core.clients import get_redis_client

logger = logging.getLogger(__name__)


@dataclass
class IdempotencyEntry:
    """Stored idempotency entry."""
    key: str
    request_hash: str
    response: Any
    timestamp: datetime
    status_code: int = 200


class IdempotencyError(Exception):
    """Raised when idempotency key is reused with different request."""
    pass


class IdempotencyManager:
    """
    Idempotency layer for API request deduplication.
    
    Industry 2026 Pattern (Stripe-inspired):
    1. Client sends X-Idempotency-Key header
    2. Server stores key -> response mapping
    3. On duplicate key with same request: return cached response
    4. On duplicate key with different request: error (409 Conflict)
    5. Keys expire after 24 hours
    
    Use cases:
    - A/B test assignments (prevent duplicate assignments)
    - Budget updates (prevent double updates)
    - Payment processing
    - Any non-idempotent write operation
    """
    
    def __init__(self, ttl_hours: int = 24):
        self.redis = get_redis_client()
        self.ttl_seconds = ttl_hours * 3600
        self.key_prefix = "idempotency:"
    
    def _hash_request(self, request_data: Dict[str, Any]) -> str:
        """Create deterministic hash of request data."""
        # Sort keys for consistency
        canonical = json.dumps(request_data, sort_keys=True, default=str)
        return hashlib.sha256(canonical.encode()).hexdigest()
    
    def _make_key(self, idempotency_key: str) -> str:
        """Create Redis key for idempotency entry."""
        return f"{self.key_prefix}{idempotency_key}"
    
    def _serialize_entry(self, entry: IdempotencyEntry) -> str:
        """Convert entry to JSON string."""
        return json.dumps({
            "key": entry.key,
            "request_hash": entry.request_hash,
            "response": entry.response,
            "timestamp": entry.timestamp.isoformat() if isinstance(entry.timestamp, datetime) else entry.timestamp,
            "status_code": entry.status_code,
        }, default=str)
    
    def _deserialize_entry(self, json_data: str) -> IdempotencyEntry:
        """Convert JSON string back to entry."""
        data = json.loads(json_data)
        return IdempotencyEntry(
            key=data["key"],
            request_hash=data["request_hash"],
            response=data["response"],
            timestamp=datetime.fromisoformat(data["timestamp"]) if isinstance(data["timestamp"], str) else data["timestamp"],
            status_code=data.get("status_code", 200),
        )
    
    async def check_idempotency(self, key: str, request_data: Dict[str, Any]) -> Optional[Any]:
        """Check for existing idempotency entry."""
        if not self.redis or not key:
            return None
        
        redis_key = self._make_key(key)
        request_hash = self._hash_request(request_data)
        
        try:
            existing_data = self.redis.get(redis_key)
            if existing_data:
                entry = self._deserialize_entry(existing_data)
                if entry.request_hash == request_hash:
                    return entry.response
                else:
                    raise IdempotencyError("Key reused with different request")
        except IdempotencyError:
            raise
        except Exception as e:
            logger.error(f"Error checking idempotency: {e}")
        
        return None
    
    async def store_response(
        self,
        key: str,
        request_data: Dict[str, Any],
        response: Any,
        status_code: int = 200
    ) -> bool:
        """Store response for idempotency key."""
        if not self.redis or not key:
            return False
        
        redis_key = self._make_key(key)
        request_hash = self._hash_request(request_data)
        
        entry = IdempotencyEntry(
            key=key,
            request_hash=request_hash,
            response=response,
            timestamp=datetime.utcnow(),
            status_code=status_code,
        )
        
        try:
            self.redis.setex(
                redis_key,
                self.ttl_seconds,
                self._serialize_entry(entry)
            )
            return True
        except Exception as e:
            logger.error(f"Failed to store idempotency entry: {e}")
            return False

    async def check_or_execute(
        self,
        idempotency_key: str,
        request_data: Dict[str, Any],
        operation: Callable[[], Any],
        status_code: int = 200
    ) -> tuple[Any, bool]:
        """
        Check for existing response or execute operation.
        
        Args:
            idempotency_key: Client-provided idempotency key
            request_data: Request payload for comparison
            operation: Async function to execute on miss
            status_code: HTTP status code for success
            
        Returns:
            Tuple of (response, is_cached)
            - is_cached=True if returned from cache
            - is_cached=False if operation was executed
            
        Raises:
            IdempotencyError: If key exists with different request data
        """
        if not self.redis:
            # Redis not available - execute without idempotency
            result = await operation()
            return result, False
        
        if not idempotency_key:
            # No idempotency key provided - execute normally
            result = await operation()
            return result, False
        
        redis_key = self._make_key(idempotency_key)
        request_hash = self._hash_request(request_data)
        
        # Check for existing entry
        try:
            existing_data = self.redis.get(redis_key)
            if existing_data:
                entry = json.loads(existing_data)
                stored_hash = entry.get("request_hash")
                
                if stored_hash != request_hash:
                    # Key reused with different request - ERROR
                    logger.warning(
                        f"Idempotency key '{idempotency_key}' reused with different request"
                    )
                    raise IdempotencyError(
                        "Idempotency key used with different request parameters"
                    )
                
                # Return cached response
                logger.debug(f"Idempotency cache hit for key: {idempotency_key}")
                return entry.get("response"), True
                
        except IdempotencyError:
            raise
        except Exception as e:
            logger.error(f"Redis error checking idempotency: {e}")
            # Fail open - execute operation
        
        # Execute operation
        try:
            response = await operation()
        except Exception:
            # Don't store failed responses
            raise
        
        # Store successful response
        entry = {
            "key": idempotency_key,
            "request_hash": request_hash,
            "response": response,
            "timestamp": datetime.utcnow().isoformat(),
            "status_code": status_code,
        }
        
        try:
            self.redis.setex(
                redis_key,
                self.ttl_seconds,
                json.dumps(entry, default=str)
            )
            logger.debug(f"Idempotency entry stored for key: {idempotency_key}")
        except Exception as e:
            logger.error(f"Failed to store idempotency entry: {e}")
            # Don't fail the request if storage fails
        
        return response, False
    
    async def get_entry(self, idempotency_key: str) -> Optional[Dict[str, Any]]:
        """Get stored idempotency entry (for debugging/admin)."""
        if not self.redis:
            return None
        
        try:
            data = self.redis.get(self._make_key(idempotency_key))
            if data:
                return json.loads(data)
        except Exception as e:
            logger.error(f"Error retrieving idempotency entry: {e}")
        
        return None
    
    async def delete_entry(self, idempotency_key: str) -> bool:
        """Manually delete idempotency entry (for admin/debugging)."""
        if not self.redis:
            return False
        
        try:
            self.redis.delete(self._make_key(idempotency_key))
            logger.info(f"Idempotency entry deleted: {idempotency_key}")
            return True
        except Exception as e:
            logger.error(f"Error deleting idempotency entry: {e}")
            return False
    
    def get_stats(self) -> Dict[str, Any]:
        """Get idempotency layer statistics."""
        if not self.redis:
            return {"enabled": False}
        
        try:
            # Count keys with idempotency prefix
            cursor = 0
            count = 0
            while True:
                cursor, keys = self.redis.scan(
                    cursor,
                    match=f"{self.key_prefix}*",
                    count=100
                )
                count += len(keys)
                if cursor == 0:
                    break
            
            return {
                "enabled": True,
                "active_keys": count,
                "ttl_hours": self.ttl_seconds / 3600,
            }
        except Exception as e:
            logger.error(f"Error getting idempotency stats: {e}")
            return {"enabled": True, "error": str(e)}


# Global idempotency manager instance
idempotency_manager = IdempotencyManager()


# Convenience function for route handlers
async def with_idempotency(
    idempotency_key: Optional[str],
    request_data: Dict[str, Any],
    operation: Callable[[], Any],
    status_code: int = 200
) -> tuple[Any, bool]:
    """
    Wrapper for idempotency-protected operations.
    
    Usage in route handler:
        response, is_cached = await with_idempotency(
            request.headers.get("X-Idempotency-Key"),
            {"user_id": user_id, "variant": variant},
            lambda: create_assignment(user_id, variant)
        )
    """
    if not idempotency_key:
        # No key provided - execute without idempotency
        result = await operation()
        return result, False
    
    return await idempotency_manager.check_or_execute(
        idempotency_key,
        request_data,
        operation,
        status_code
    )

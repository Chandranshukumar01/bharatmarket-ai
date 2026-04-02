"""Instrumented Redis client wrapper with Prometheus metrics.

This module wraps Redis operations to automatically record:
- Operation latency (redis_latency_ms histogram)
- Hit/miss rates (cache_operations counter)
- Connection pool stats
"""

import time
import functools
from typing import Any, Optional, Callable

try:
    from backend.observability.metrics import (
        record_redis_latency,
        record_cache_operation,
        record_connection_pool_stats,
    )
    METRICS_AVAILABLE = True
except ImportError:
    METRICS_AVAILABLE = False

import structlog

logger = structlog.get_logger(__name__)


def instrument_redis_method(operation: str):
    """Decorator to instrument Redis methods with latency tracking.
    
    Args:
        operation: The Redis operation name (get, set, delete, etc.)
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            if not METRICS_AVAILABLE:
                return await func(*args, **kwargs)
            
            start_time = time.perf_counter()
            result = None
            result_type = "miss"  # Default assumption
            
            try:
                result = await func(*args, **kwargs)
                
                # Determine hit/miss based on operation and result
                if operation == "get":
                    result_type = "hit" if result else "miss"
                elif operation in ("set", "delete", "expire"):
                    result_type = "success" if result else "error"
                else:
                    result_type = "success" if result else "miss"
                
                return result
            except Exception:
                result_type = "error"
                raise
            finally:
                duration_ms = (time.perf_counter() - start_time) * 1000
                record_redis_latency(operation, result_type, duration_ms)
                
                # Also record cache operation counter for layer tracking
                if operation in ("get", "set", "delete"):
                    record_cache_operation(operation, result_type, layer="l2")
        
        return wrapper
    return decorator


class InstrumentedRedis:
    """Wrapper for Redis client that instruments all operations.
    
    Usage:
        from backend.infrastructure.redis_instrumented import InstrumentedRedis
        redis = InstrumentedRedis(raw_redis_client)
        value = await redis.get("my_key")  # Automatically instrumented
    """
    
    def __init__(self, client: Any):
        self._client = client
        self._pool_stats_logged = False
    
    async def _log_pool_stats_once(self):
        """Log connection pool stats once on first operation."""
        if self._pool_stats_logged or not METRICS_AVAILABLE:
            return
        
        try:
            if hasattr(self._client, 'connection_pool'):
                pool = self._client.connection_pool
                active = len(pool._in_use_connections) if hasattr(pool, '_in_use_connections') else 0
                max_size = pool.max_connections if hasattr(pool, 'max_connections') else 100
                record_connection_pool_stats("redis", active, max_size, "default")
                self._pool_stats_logged = True
        except Exception:
            pass  # Silently fail pool stats collection
    
    @instrument_redis_method("get")
    async def get(self, key: str) -> Optional[str]:
        """Get value from Redis with instrumentation."""
        await self._log_pool_stats_once()
        return await self._client.get(key)
    
    @instrument_redis_method("set")
    async def set(self, key: str, value: Any, **kwargs) -> bool:
        """Set value in Redis with instrumentation."""
        await self._log_pool_stats_once()
        return await self._client.set(key, value, **kwargs)
    
    @instrument_redis_method("delete")
    async def delete(self, *keys: str) -> int:
        """Delete keys from Redis with instrumentation."""
        await self._log_pool_stats_once()
        return await self._client.delete(*keys)
    
    @instrument_redis_method("expire")
    async def expire(self, key: str, seconds: int) -> bool:
        """Set expiration on key with instrumentation."""
        await self._log_pool_stats_once()
        return await self._client.expire(key, seconds)
    
    @instrument_redis_method("ttl")
    async def ttl(self, key: str) -> int:
        """Get TTL of key with instrumentation."""
        await self._log_pool_stats_once()
        return await self._client.ttl(key)
    
    @instrument_redis_method("exists")
    async def exists(self, *keys: str) -> int:
        """Check if keys exist with instrumentation."""
        await self._log_pool_stats_once()
        return await self._client.exists(*keys)
    
    @instrument_redis_method("ping")
    async def ping(self) -> bool:
        """Ping Redis server with instrumentation."""
        await self._log_pool_stats_once()
        return await self._client.ping()
    
    @instrument_redis_method("flushdb")
    async def flushdb(self) -> bool:
        """Flush database with instrumentation."""
        await self._log_pool_stats_once()
        return await self._client.flushdb()
    
    # Pass-through methods without instrumentation
    def __getattr__(self, name: str) -> Any:
        """Pass through any other methods to the underlying client."""
        return getattr(self._client, name)


def get_instrumented_redis() -> Optional[InstrumentedRedis]:
    """Get an instrumented Redis client.
    
    Returns:
        InstrumentedRedis wrapper or None if Redis not configured
    """
    from backend.infrastructure.redis_client import get_redis_client
    
    client = get_redis_client()
    if client:
        return InstrumentedRedis(client)
    return None

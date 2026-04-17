"""Redis Manager - Context-managed lifecycle for Redis connections.

2026 Industrial-grade implementation with context-manager pattern
to enforce automatic resource cleanup and prevent connection pool leaks.

Phase 3: No manual .close() required - lifecycle is bound to scope.
"""

from typing import Optional
import redis.asyncio as redis


class RedisManager:
    """Manages Redis connections with automatic lifecycle via context manager.
    
    Phase 3 Design: No global singleton, no manual close().
    Resource lifecycle is bound to context scope (lifespan or request).
    
    Usage (Lifespan-bound):
        @asynccontextmanager
        async def lifespan(app):
            async with RedisManager(redis_url) as redis:
                app.state.redis = redis
                yield
            # Auto-cleanup on shutdown
    
    Usage (Dependency injection):
        async def get_redis():
            async with RedisManager(redis_url) as redis:
                yield redis
    """
    
    def __init__(self, url: str):
        self._url = url
        self._client: Optional[redis.Redis] = None
    
    async def __aenter__(self) -> redis.Redis:
        """Enter context - create connection pool with 2026 optimizations."""
        self._client = redis.from_url(
            self._url,
            decode_responses=True,
            max_connections=50,
            # 2026: Connection reliability optimizations
            socket_timeout=5.0,              # Prevent hanging connections
            socket_connect_timeout=2.0,      # Fast fail on connection issues
            retry_on_timeout=True,         # Auto-retry transient failures
            health_check_interval=30,       # Validate connections periodically
            socket_keepalive=True,          # Keep connections alive
        )
        return self._client
    
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Exit context - guaranteed cleanup."""
        if self._client:
            await self._client.close()
            await self._client.connection_pool.disconnect()
            self._client = None
    
    @property
    def client(self) -> redis.Redis:
        """Get Redis client (only valid within context)."""
        if self._client is None:
            raise RuntimeError("RedisManager not in context. Use 'async with'.")
        return self._client

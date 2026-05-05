"""
Production Database Connection Pooling Configuration
Optimized for 10k RPS, p95 < 50ms
"""

from typing import Optional
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from redis.asyncio import Redis, ConnectionPool as RedisPool
from neo4j import AsyncGraphDatabase

from backend.core.config import get_settings

settings = get_settings()

# PostgreSQL Connection Pool
# Tuned for high throughput with asyncpg driver
POSTGRES_POOL_CONFIG = {
    "pool_size": 20,              # Base connections
    "max_overflow": 10,          # Extra connections under load
    "pool_pre_ping": True,       # Verify connections before use
    "pool_recycle": 300,         # Recycle connections every 5 min
    "pool_timeout": 30,          # Wait for available connection
    "echo": False,               # Disable SQL logging in production
}

def create_postgres_engine(database_url: Optional[str] = None):
    """Create async PostgreSQL engine with pooling."""
    url = database_url or settings.database_url
    
    # Ensure asyncpg driver
    if url and url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    
    return create_async_engine(url, **POSTGRES_POOL_CONFIG)


# Redis Connection Pool
# Optimized for high-frequency cache operations
REDIS_POOL_CONFIG = {
    "max_connections": 50,         # Max connections in pool
    "retry_on_timeout": True,      # Auto-retry failed connections
    "socket_connect_timeout": 5,   # Connection timeout
    "socket_keepalive": True,      # Keep connections alive
    "health_check_interval": 30,   # Health check every 30s
}

def create_redis_pool(redis_url: Optional[str] = None) -> Redis:
    """Create Redis connection pool."""
    url = redis_url or settings.redis_url
    
    pool = RedisPool.from_url(url, **REDIS_POOL_CONFIG)
    return Redis(connection_pool=pool)


# Neo4j Connection Pool
# Optimized for graph queries (attribution/analytics)
NEO4J_POOL_CONFIG = {
    "max_connection_pool_size": 50,      # Connection pool size
    "connection_acquisition_timeout": 5,  # Max wait for connection
    "max_transaction_retry_time": 30,   # Transaction retry timeout
    "resolver": None,                    # Use default resolver
}

def create_neo4j_driver(neo4j_uri: Optional[str] = None):
    """Create Neo4j async driver with pooling."""
    uri = neo4j_uri or settings.neo4j_uri
    
    return AsyncGraphDatabase.driver(
        uri,
        auth=(settings.neo4j_user, settings.neo4j_password),
        **NEO4J_POOL_CONFIG
    )


# Session Management
# Production-grade session handling with automatic cleanup

class DatabaseManager:
    """Centralized database connection manager for production."""
    
    def __init__(self):
        self._postgres_engine = None
        self._redis_client = None
        self._neo4j_driver = None
        self._session_maker = None
    
    async def initialize(self):
        """Initialize all database connections."""
        # PostgreSQL
        self._postgres_engine = create_postgres_engine()
        self._session_maker = async_sessionmaker(
            self._postgres_engine,
            expire_on_commit=False,
            autoflush=False
        )
        
        # Redis
        self._redis_client = create_redis_pool()
        
        # Neo4j
        self._neo4j_driver = create_neo4j_driver()
        
        print("[DB MANAGER] All connections initialized with pooling")
    
    @asynccontextmanager
    async def postgres_session(self):
        """Get PostgreSQL session with automatic cleanup."""
        session = self._session_maker()
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
    
    @property
    def redis(self) -> Redis:
        """Get Redis client (thread-safe with pool)."""
        return self._redis_client
    
    @property
    def neo4j(self):
        """Get Neo4j driver."""
        return self._neo4j_driver
    
    async def close(self):
        """Gracefully close all connections."""
        if self._postgres_engine:
            await self._postgres_engine.dispose()
        
        if self._redis_client:
            await self._redis_client.close()
        
        if self._neo4j_driver:
            await self._neo4j_driver.close()
        
        print("[DB MANAGER] All connections closed")


# Global instance (initialized in app lifespan)
db_manager = DatabaseManager()


# Fast dependency injection
async def get_db_session():
    """FastAPI dependency for database sessions."""
    async with db_manager.postgres_session() as session:
        yield session


async def get_redis():
    """FastAPI dependency for Redis."""
    return db_manager.redis


async def get_neo4j():
    """FastAPI dependency for Neo4j."""
    return db_manager.neo4j

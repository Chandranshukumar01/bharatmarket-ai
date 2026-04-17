"""Example endpoint demonstrating Redis caching with @cached decorator.

This is an example showing how to use the new caching layer for 5k RPS target.
Copy this pattern to your actual endpoints.
"""

import logging
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.decorators.cache import cached, invalidate_cache
from backend.services.cache import CacheService, get_cache

router = APIRouter(prefix="/examples", tags=["Cache Examples"])
logger = logging.getLogger(__name__)


class UserProfile(BaseModel):
    """Example user profile model."""
    user_id: int
    name: str
    email: str
    city: str
    business_type: str


# ============================================================================
# EXAMPLE 1: Simple caching with TTL
# ============================================================================

@router.get("/users/{user_id}", response_model=UserProfile)
@cached(key_fn=lambda user_id: f"user:profile:{user_id}", ttl=600)  # 10 min cache
async def get_user_profile(
    user_id: int,
    cache: CacheService = Depends(get_cache)
):
    """
    Get user profile with 10-minute Redis cache.
    
    First call: Fetches from DB (~50ms)
    Subsequent calls: Returns from cache (~5ms) for 10 minutes
    """
    logger.info(f"Cache miss for user {user_id} - fetching from DB")
    
    # Simulate database fetch
    # In real code: user = await db.fetch_one("SELECT * FROM users WHERE id = $1", user_id)
    user = UserProfile(
        user_id=user_id,
        name=f"User {user_id}",
        email=f"user{user_id}@example.com",
        city="jaipur",
        business_type="jewelry"
    )
    
    return user


# ============================================================================
# EXAMPLE 2: Cache with composite key
# ============================================================================

@router.get("/users/{user_id}/orders")
@cached(
    key_fn=lambda user_id, status="all", page=1: f"user:{user_id}:orders:{status}:page{page}",
    ttl=300  # 5 min cache for order lists
)
async def get_user_orders(
    user_id: int,
    status: str = "all",
    page: int = 1,
    cache: CacheService = Depends(get_cache)
):
    """
    Get user orders with composite cache key.
    
    Cache key format: user:{user_id}:orders:{status}:page{page}
    Examples:
      - user:123:orders:all:page1
      - user:123:orders:pending:page2
    """
    logger.info(f"Cache miss for user {user_id} orders (status={status}, page={page})")
    
    # Simulate database fetch
    return {
        "user_id": user_id,
        "status": status,
        "page": page,
        "orders": ["order_1", "order_2"]  # Simplified
    }


# ============================================================================
# EXAMPLE 3: Cache invalidation on update
# ============================================================================

class UserUpdate(BaseModel):
    name: str
    email: str


@router.put("/users/{user_id}")
@invalidate_cache([
    "user:profile:{user_id}",           # Invalidate profile
    "user:{user_id}:orders:*"           # Invalidate all order lists for user
])
async def update_user(
    user_id: int,
    update: UserUpdate,
    cache: CacheService = Depends(get_cache)
):
    """
    Update user and invalidate related cache entries.
    
    This ensures cached data is fresh after updates.
    """
    logger.info(f"Updating user {user_id} and invalidating cache")
    
    # Simulate database update
    # await db.execute("UPDATE users SET name=$1, email=$2 WHERE id=$3", 
    #                  update.name, update.email, user_id)
    
    # Cache is automatically invalidated by decorator
    return {
        "user_id": user_id,
        "name": update.name,
        "email": update.email,
        "cache_invalidated": True
    }


# ============================================================================
# EXAMPLE 4: Manual cache operations
# ============================================================================

@router.post("/cache/clear/{pattern}")
async def clear_cache_pattern(
    pattern: str,
    cache: CacheService = Depends(get_cache)
):
    """
    Clear cache by pattern (admin use only).
    
    Examples:
      - user:123:*  (clear all for user 123)
      - user:*:orders:pending:*  (clear all pending orders)
    """
    deleted_count = await cache.delete_pattern(pattern)
    
    return {
        "pattern": pattern,
        "keys_deleted": deleted_count
    }


@router.get("/cache/stats")
async def get_cache_stats(
    cache: CacheService = Depends(get_cache)
):
    """Get basic cache statistics."""
    # Note: For detailed stats, use Redis INFO command or redis-exporter
    info = await cache.redis.info()
    
    return {
        "redis_version": info.get("redis_version"),
        "used_memory_human": info.get("used_memory_human"),
        "connected_clients": info.get("connected_clients"),
        "total_commands_processed": info.get("total_commands_processed"),
        "keyspace_hits": info.get("keyspace_hits"),
        "keyspace_misses": info.get("keyspace_misses"),
        "hit_rate": calculate_hit_rate(info)
    }


def calculate_hit_rate(info: dict) -> float:
    """Calculate cache hit rate from Redis INFO."""
    hits = int(info.get("keyspace_hits", 0))
    misses = int(info.get("keyspace_misses", 0))
    total = hits + misses
    
    if total == 0:
        return 0.0
    
    return round(hits / total * 100, 2)


# ============================================================================
# TTL Strategy Reference (for your actual endpoints)
# ============================================================================
"""
RECOMMENDED TTL VALUES BY DATA TYPE:

Data Type          | TTL    | Pattern
-------------------|--------|---------------------------
User profiles      | 600s   | user:profile:{id}
Product catalog    | 3600s  | catalog:product:{id}
Search results     | 120s   | search:{query_hash}
Analytics/counts   | 300s   | analytics:{metric}
Session data       | 86400s | session:{token}
Rate limits        | 60s    | ratelimit:{key}

CACHE KEY NAMING CONVENTION:
{service}:{entity}:{id}:{attribute?}

Examples:
  user:profile:123
  user:123:orders:pending
  catalog:product:456
  search:sha256_hash
"""

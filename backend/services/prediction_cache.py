"""Redis caching layer for festival predictions.

Provides smart caching with TTL for festival predictions that don't change often.
Cache hit: < 5ms, Cache miss: compute and store
"""

import json
import time
from functools import wraps
from typing import Any, Callable, Optional

from backend.services.clients import get_redis_client


def festival_city_key(festival: str, city: str, *args, **kwargs) -> str:
    """Build cache key for festival prediction."""
    return f"prediction:{festival.lower()}:{city.lower()}"


def cached(
    ttl: int = 3600 * 24,  # 24 hours default
    key_builder: Optional[Callable] = None,
    prefix: str = "cache"
):
    """Decorator to cache function results in Redis.
    
    Args:
        ttl: Time to live in seconds
        key_builder: Function to build cache key from arguments
        prefix: Key prefix for namespacing
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            redis = get_redis_client()
            
            # Build cache key
            if key_builder:
                cache_key = key_builder(*args, **kwargs)
            else:
                # Default key from function name and args
                key_parts = [prefix, func.__name__]
                for arg in args:
                    key_parts.append(str(arg).lower().replace(" ", "_"))
                for k, v in sorted(kwargs.items()):
                    key_parts.append(f"{k}:{str(v).lower().replace(' ', '_')}")
                cache_key = ":".join(key_parts)
            
            # Try to get from cache
            if redis:
                try:
                    start = time.time()
                    cached_value = redis.get(cache_key)
                    cache_time = (time.time() - start) * 1000
                    
                    if cached_value:
                        return {
                            "result": json.loads(cached_value),
                            "cached": True,
                            "cache_time_ms": round(cache_time, 2),
                        }
                except Exception as e:
                    # Log but don't fail on cache error
                    print(f"Cache read error: {e}")
            
            # Compute result
            result = await func(*args, **kwargs)
            
            # Store in cache
            if redis and result:
                try:
                    redis.setex(
                        cache_key,
                        ttl,
                        json.dumps(result, default=str)
                    )
                except Exception as e:
                    print(f"Cache write error: {e}")
            
            return {
                "result": result,
                "cached": False,
                "cache_time_ms": None,
            }
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            redis = get_redis_client()
            
            # Build cache key
            if key_builder:
                cache_key = key_builder(*args, **kwargs)
            else:
                key_parts = [prefix, func.__name__]
                for arg in args:
                    key_parts.append(str(arg).lower().replace(" ", "_"))
                for k, v in sorted(kwargs.items()):
                    key_parts.append(f"{k}:{str(v).lower().replace(' ', '_')}")
                cache_key = ":".join(key_parts)
            
            # Try to get from cache
            if redis:
                try:
                    start = time.time()
                    cached_value = redis.get(cache_key)
                    cache_time = (time.time() - start) * 1000
                    
                    if cached_value:
                        return {
                            "result": json.loads(cached_value),
                            "cached": True,
                            "cache_time_ms": round(cache_time, 2),
                        }
                except Exception as e:
                    print(f"Cache read error: {e}")
            
            # Compute result
            result = func(*args, **kwargs)
            
            # Store in cache
            if redis and result:
                try:
                    redis.setex(
                        cache_key,
                        ttl,
                        json.dumps(result, default=str)
                    )
                except Exception as e:
                    print(f"Cache write error: {e}")
            
            return {
                "result": result,
                "cached": False,
                "cache_time_ms": None,
            }
        
        # Return appropriate wrapper based on if func is async
        import inspect
        if inspect.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper
    
    return decorator


class PredictionCache:
    """Cache manager for festival predictions."""
    
    def __init__(self):
        self.redis = get_redis_client()
    
    async def get_prediction(self, festival: str, city: str) -> Optional[dict]:
        """Get cached prediction for festival/city."""
        if not self.redis:
            return None
        
        key = festival_city_key(festival, city)
        try:
            data = self.redis.get(key)
            if data:
                return json.loads(data)
        except Exception as e:
            print(f"Cache get error: {e}")
        
        return None
    
    async def set_prediction(
        self,
        festival: str,
        city: str,
        prediction: dict,
        ttl: int = 3600 * 24
    ) -> bool:
        """Cache prediction for festival/city."""
        if not self.redis:
            return False
        
        key = festival_city_key(festival, city)
        try:
            self.redis.setex(key, ttl, json.dumps(prediction, default=str))
            return True
        except Exception as e:
            print(f"Cache set error: {e}")
            return False
    
    async def invalidate_prediction(self, festival: str, city: str) -> bool:
        """Invalidate cached prediction."""
        if not self.redis:
            return False
        
        key = festival_city_key(festival, city)
        try:
            self.redis.delete(key)
            return True
        except Exception as e:
            print(f"Cache invalidate error: {e}")
            return False
    
    def get_cache_stats(self) -> dict:
        """Get cache statistics."""
        if not self.redis:
            return {"available": False}
        
        try:
            info = self.redis.info()
            return {
                "available": True,
                "used_memory_human": info.get("used_memory_human"),
                "connected_clients": info.get("connected_clients"),
                "hit_rate": info.get("keyspace_hits", 0) / max(1, info.get("keyspace_hits", 0) + info.get("keyspace_misses", 0)),
            }
        except Exception as e:
            return {"available": False, "error": str(e)}


# Global cache instance
_prediction_cache: Optional[PredictionCache] = None


def get_prediction_cache() -> PredictionCache:
    """Get or create prediction cache singleton."""
    global _prediction_cache
    if _prediction_cache is None:
        _prediction_cache = PredictionCache()
    return _prediction_cache


# Convenience decorator for festival predictions

def cache_prediction(ttl: int = 3600 * 24):
    """Decorator to cache festival predictions."""
    return cached(
        ttl=ttl,
        key_builder=lambda festival, city, *args, **kwargs: festival_city_key(festival, city),
        prefix="prediction"
    )

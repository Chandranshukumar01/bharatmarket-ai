"""Cache decorators for FastAPI endpoints."""

import json
from functools import wraps
from typing import Callable, Any, Optional

from backend.services.cache import CacheService, get_cache


def cached(key_fn: Callable, ttl: int = 300):
    """Cache decorator with custom key function.
    
    Args:
        key_fn: Function that generates cache key from args/kwargs
        ttl: Time-to-live in seconds
    
    Example:
        @cached(lambda user_id: f"user:{user_id}", ttl=600)
        async def get_user(user_id: int, cache: CacheService):
            return await fetch_user(user_id)
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Get cache service
            cache = kwargs.get('cache')
            if cache is None:
                cache = await get_cache()
            
            # Build cache key
            key = key_fn(*args, **kwargs)
            
            # Try cache first
            data = await cache.get(key)
            if data is not None:
                return data
            
            # Cache miss - execute function
            result = await func(*args, **kwargs)
            
            # Store in cache
            await cache.set(key, result, ttl)
            
            return result
        return wrapper
    return decorator


def invalidate_cache(key_patterns: list):
    """Invalidate cache keys after function execution.
    
    Args:
        key_patterns: List of key patterns to delete
    
    Example:
        @invalidate_cache(["user:{user_id}", "user:{user_id}:orders"])
        async def update_user(user_id: int, cache: CacheService):
            return await update_in_db(user_id)
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Get cache service
            cache = kwargs.get('cache')
            if cache is None:
                cache = await get_cache()
            
            # Execute function
            result = await func(*args, **kwargs)
            
            # Build and delete cache keys
            bound_args = dict(zip(func.__code__.co_varnames, args))
            bound_args.update(kwargs)
            
            for pattern in key_patterns:
                try:
                    key = pattern.format(**bound_args)
                    await cache.delete(key)
                except KeyError:
                    # Pattern key not in args, try as literal
                    await cache.delete(pattern)
            
            return result
        return wrapper
    return decorator

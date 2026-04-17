"""Cache decorators for FastAPI endpoints."""

import inspect
import json
from functools import wraps
from typing import Callable, Any, Optional

from backend.core.cache.manager import IntelligentCache as CacheService, get_cache


def _call_key_fn(key_fn: Callable, *args, **kwargs) -> str:
    sig = inspect.signature(key_fn)
    params = list(sig.parameters.keys())
    if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()):
        return key_fn(*args, **kwargs)
    if any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in sig.parameters.values()):
        filtered_kwargs = {k: v for k, v in kwargs.items() if k in params}
        return key_fn(*args, **filtered_kwargs)
    if params and args:
        return key_fn(*args)
    elif kwargs:
        filtered_kwargs = {k: v for k, v in kwargs.items() if k in params}
        if filtered_kwargs:
            return key_fn(**filtered_kwargs)
    return key_fn()


def cached(key_fn: Callable, ttl: int = 300):
    """Cache decorator with custom key function."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            cache = kwargs.get('cache')
            if cache is None:
                cache = await get_cache()

            key = _call_key_fn(key_fn, *args, **kwargs)

            try:
                cache_get = cache.get(key)
                if hasattr(cache_get, '__await__'):
                    data = await cache_get
                else:
                    data = cache_get
            except (TypeError, AttributeError):
                data = None

            if data is not None:
                # Reject non-serializable values (e.g. MagicMock in tests)
                try:
                    json.dumps(data)
                    return data
                except (TypeError, ValueError):
                    data = None

            result = await func(*args, **kwargs)

            try:
                cache_set = cache.set(key, result, ttl)
                if hasattr(cache_set, '__await__'):
                    await cache_set
            except (TypeError, AttributeError):
                pass

            return result
        return wrapper
    return decorator


def invalidate_cache(key_patterns: list):
    """Invalidate cache keys after function execution."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            cache = kwargs.get('cache')
            if cache is None:
                cache = await get_cache()
            result = await func(*args, **kwargs)
            bound_args = dict(zip(func.__code__.co_varnames, args))
            bound_args.update(kwargs)
            for pattern in key_patterns:
                try:
                    key = pattern.format(**bound_args)
                    await cache.delete(key)
                except KeyError:
                    await cache.delete(pattern)
            return result
        return wrapper
    return decorator

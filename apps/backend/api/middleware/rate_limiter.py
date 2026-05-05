"""Production rate limiting with Redis backend.

2026 P2 UPGRADE: Prevents DoS and cost overruns.
Non-negotiable for production APIs.

Phase 2C FIX: Added 200ms timeout on Redis pipeline to prevent event loop
stalls during Redis degradation. Fails open (allows request) on timeout.
"""

import asyncio
import time
import hashlib
from typing import Optional, Callable
from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
import logging

logger = logging.getLogger(__name__)


class RateLimiter:
    """Redis-backed rate limiter for production.
    
    Supports:
    - Per-IP limiting
    - Per-API-key limiting  
    - Per-user limiting (if authenticated)
    - Sliding window algorithm
    """
    
    # Phase 2C: Tight timeout prevents rate limiter from blocking event loop
    # during Redis latency/failure. 200ms = fail fast, fail open.
    REDIS_TIMEOUT_SECONDS = 0.2

    def __init__(
        self,
        redis_client=None,
        default_limit: int = 5,  # requests
        default_window: int = 60,  # seconds
        key_func: Optional[Callable[[Request], str]] = None,
    ):
        self.redis = redis_client
        self.default_limit = default_limit
        self.default_window = default_window
        self.key_func = key_func or self._default_key_func
        
        # In-memory fallback if Redis unavailable (NOT for production)
        self._local_cache = {}
    
    def _default_key_func(self, request: Request) -> str:
        """Default: rate limit by IP + API key combination."""
        ip = request.client.host if request.client else "unknown"
        api_key = request.headers.get("x-api-key", "")
        
        # Hash to prevent key injection
        key = hashlib.sha256(f"{ip}:{api_key}".encode()).hexdigest()[:16]
        return f"rate_limit:{key}"
    
    async def is_allowed(self, request: Request) -> tuple[bool, dict]:
        """
        Check if request is allowed under rate limit.
        
        Returns:
            (allowed: bool, metadata: dict with remaining, reset_time)
        
        Phase 2C: Fails open (allows request) if Redis is slow or unavailable.
        A 200ms timeout ensures the rate limiter never stalls the event loop
        during chaos experiments (Redis latency injection, Redis hard failure).
        """
        key = self.key_func(request)
        now = int(time.time())
        window_start = now - self.default_window
        
        if self.redis:
            try:
                pipe = self.redis.pipeline()
                
                # Remove old entries outside window
                pipe.zremrangebyscore(key, 0, window_start)
                # Count current entries in window
                pipe.zcard(key)
                # Add current request
                pipe.zadd(key, {str(now): now})
                # Set expiry on the key
                pipe.expire(key, self.default_window)
                
                # Phase 2C FIX: Hard timeout on pipeline execution.
                # Without this, 200ms Redis latency × 5 pipeline ops = 1s blocked
                # per request → event loop stalls → cascading failures.
                results = await asyncio.wait_for(
                    pipe.execute(),
                    timeout=self.REDIS_TIMEOUT_SECONDS,
                )
                current_count = results[1]  # zcard result
                
                allowed = current_count <= self.default_limit
                remaining = max(0, self.default_limit - current_count)
                reset_time = now + self.default_window

                return allowed, {
                    "limit": self.default_limit,
                    "remaining": remaining,
                    "reset": reset_time,
                    "window": self.default_window,
                }
                
            except asyncio.TimeoutError:
                # Redis too slow → fail open (allow request, don't block user)
                logger.warning(
                    f"Rate limiter Redis timeout ({self.REDIS_TIMEOUT_SECONDS}s) — failing open"
                )
                return True, {"error": "rate_limit_timeout", "allowed": True}
            except Exception as e:
                # Redis unavailable → fail open
                logger.warning(f"Rate limiter Redis error: {e} — failing open")
                return True, {"error": "rate_limit_unavailable", "allowed": True}
        else:
            # In-memory fallback (resets on restart, NOT production-safe)
            return self._in_memory_check(key, now)
    
    def _in_memory_check(self, key: str, now: int) -> tuple[bool, dict]:
        """In-memory sliding window (fallback only)."""
        if key not in self._local_cache:
            self._local_cache[key] = []
        
        window_start = now - self.default_window
        self._local_cache[key] = [t for t in self._local_cache[key] if t > window_start]
        
        current_count = len(self._local_cache[key])
        allowed = current_count < self.default_limit
        
        if allowed:
            self._local_cache[key].append(now)
        
        remaining = max(0, self.default_limit - current_count - (1 if allowed else 0))
        
        return allowed, {
            "limit": self.default_limit,
            "remaining": remaining,
            "reset": now + self.default_window,
            "window": self.default_window,
        }


class ProductionRateLimitMiddleware(BaseHTTPMiddleware):
    """Middleware to apply rate limiting to all requests."""
    
    def __init__(self, app, limiter: RateLimiter):
        super().__init__(app)
        self.limiter = limiter
    
    async def dispatch(self, request: Request, call_next):
        # Skip rate limiting for health checks
        if request.url.path in ["/health", "/health/live", "/health/ready", "/ping"]:
            return await call_next(request)
        
        allowed, metadata = await self.limiter.is_allowed(request)
        
        if not allowed:
            logger.warning(f"Rate limit exceeded for {request.client.host}")
            raise HTTPException(
                status_code=429,
                detail={
                    "error": "rate_limit_exceeded",
                    "message": f"Rate limit: {metadata['limit']} requests per {metadata['window']} seconds",
                    "retry_after": metadata['reset'] - int(time.time()),
                }
            )
        
        response = await call_next(request)
        
        # Add rate limit headers (skip if metadata has error key)
        if "error" not in metadata:
            response.headers["X-RateLimit-Limit"] = str(metadata["limit"])
            response.headers["X-RateLimit-Remaining"] = str(metadata["remaining"])
            response.headers["X-RateLimit-Reset"] = str(metadata["reset"])
        
        return response


# Endpoint-specific rate limits
CAMPAIGN_GENERATION_LIMIT = 5   # 5 per minute
ANALYTICS_LIMIT = 30            # 30 per minute
HEALTH_CHECK_LIMIT = 100        # 100 per minute (generous)


def get_rate_limit_config(path: str) -> tuple[int, int]:
    """Get rate limit (requests, window_seconds) for path."""
    if "/campaigns/generate" in path:
        return (CAMPAIGN_GENERATION_LIMIT, 60)
    elif "/analytics" in path:
        return (ANALYTICS_LIMIT, 60)
    elif "/health" in path:
        return (HEALTH_CHECK_LIMIT, 60)
    else:
        return (30, 60)  # Default: 30 req/min

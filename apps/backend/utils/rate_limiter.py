"""Rate limiting utility for BharatMarket AI.

Provides high-performance rate limiting with Redis backend and in-memory fallback.
"""

import time
import logging
from typing import Dict, Tuple, Optional
from backend.core.clients import get_redis_client

logger = logging.getLogger(__name__)

class RateLimiter:
    """Rate limiter with sliding window (approximate via fixed window)."""

    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._memory: Dict[str, Tuple[int, float]] = {}

    async def allow_request(self, identifier: str) -> bool:
        """Return True if request is allowed, False if rate limited."""
        if self.max_requests <= 0:
            return True

        now = time.time()
        window_id = int(now // self.window_seconds)
        
        # Try Redis first
        client = get_redis_client()
        if client:
            key = f"rl:{identifier}:{window_id}"
            try:
                count = await client.incr(key)
                if count == 1:
                    await client.expire(key, self.window_seconds)
                return count <= self.max_requests
            except Exception as e:
                logger.warning(f"Redis rate limiter failed, falling back to memory: {e}")

        # In-memory fallback
        count, start = self._memory.get(identifier, (0, now))
        
        if now - start >= self.window_seconds:
            count = 0
            start = now
            
        count += 1
        self._memory[identifier] = (count, start)
        
        return count <= self.max_requests

"""
Circuit Breaker Pattern for External Service Resilience.

2026 FIX: Implements circuit breaker pattern for Redis and other external services
to fail fast when services are degraded, preventing cascade failures.
"""

from __future__ import annotations

import asyncio
import logging
import time
from enum import Enum
from typing import Any, Callable, Optional, TypeVar

T = TypeVar("T")

logger = logging.getLogger(__name__)


class CircuitState(Enum):
    """Circuit breaker states."""
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Failing, reject requests
    HALF_OPEN = "half_open"  # Testing if service recovered


class CircuitBreaker:
    """
    Circuit breaker for external service calls.
    
    2026 Pattern: Prevents cascade failures by failing fast when
    external services (Redis, DB) are degraded.
    
    Usage:
        breaker = CircuitBreaker(failure_threshold=5, recovery_timeout=30)
        
        async with breaker:
            result = await redis_client.get(key)
    """
    
    def __init__(
        self,
        name: str,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
        expected_exception: type = Exception,
        half_open_max_calls: int = 3,
    ):
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception
        self.half_open_max_calls = half_open_max_calls
        
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._last_failure_time: Optional[float] = None
        self._half_open_calls = 0
        self._lock = asyncio.Lock()
    
    @property
    def state(self) -> CircuitState:
        """Current circuit state."""
        return self._state
    
    async def call(self, func: Callable[..., Any], *args, **kwargs) -> Any:
        """
        Execute function with circuit breaker protection.
        
        Args:
            func: Async function to call
            *args, **kwargs: Arguments to pass to func
            
        Returns:
            Result from func
            
        Raises:
            CircuitBreakerOpen: If circuit is open
            Exception: Original exception if call fails
        """
        async with self._lock:
            await self._update_state()
            
            if self._state == CircuitState.OPEN:
                logger.warning(f"Circuit breaker '{self.name}' is OPEN - rejecting request")
                raise CircuitBreakerOpen(f"Circuit breaker '{self.name}' is open")
            
            if self._state == CircuitState.HALF_OPEN:
                if self._half_open_calls >= self.half_open_max_calls:
                    logger.warning(f"Circuit '{self.name}' half-open limit reached")
                    raise CircuitBreakerOpen(f"Circuit breaker '{self.name}' is half-open limit")
                self._half_open_calls += 1
        
        # Execute outside lock
        try:
            result = await func(*args, **kwargs)
            await self._on_success()
            return result
        except self.expected_exception as e:
            await self._on_failure()
            raise
    
    async def _update_state(self):
        """Update circuit state based on time and failures."""
        if self._state == CircuitState.OPEN:
            # Check if recovery timeout has passed
            if self._last_failure_time:
                elapsed = time.time() - self._last_failure_time
                if elapsed >= self.recovery_timeout:
                    logger.info(f"Circuit '{self.name}' transitioning to HALF_OPEN")
                    self._state = CircuitState.HALF_OPEN
                    self._half_open_calls = 0
                    self._success_count = 0
    
    async def _on_success(self):
        """Handle successful call."""
        async with self._lock:
            if self._state == CircuitState.HALF_OPEN:
                self._success_count += 1
                # If enough successes in half-open, close the circuit
                if self._success_count >= self.half_open_max_calls:
                    logger.info(f"Circuit '{self.name}' recovered - transitioning to CLOSED")
                    self._state = CircuitState.CLOSED
                    self._failure_count = 0
                    self._half_open_calls = 0
            elif self._state == CircuitState.CLOSED:
                # Reset failure count on success
                if self._failure_count > 0:
                    self._failure_count = 0
    
    async def _on_failure(self):
        """Handle failed call."""
        async with self._lock:
            self._failure_count += 1
            self._last_failure_time = time.time()
            
            if self._state == CircuitState.HALF_OPEN:
                # If fails in half-open, go back to open
                logger.warning(f"Circuit '{self.name}' failed in HALF_OPEN - transitioning to OPEN")
                self._state = CircuitState.OPEN
            elif self._state == CircuitState.CLOSED:
                if self._failure_count >= self.failure_threshold:
                    logger.error(
                        f"Circuit '{self.name}' exceeded failure threshold "
                        f"({self.failure_threshold}) - transitioning to OPEN"
                    )
                    self._state = CircuitState.OPEN
    
    def get_stats(self) -> dict:
        """Get circuit breaker statistics."""
        return {
            "name": self.name,
            "state": self._state.value,
            "failure_count": self._failure_count,
            "success_count": self._success_count,
            "half_open_calls": self._half_open_calls,
            "last_failure_time": self._last_failure_time,
        }


class CircuitBreakerOpen(Exception):
    """Exception raised when circuit breaker is open."""
    pass


class RedisCircuitBreaker:
    """Circuit breaker specifically for Redis operations."""
    
    _instance: Optional[CircuitBreaker] = None
    
    @classmethod
    def get(cls) -> CircuitBreaker:
        """Get singleton Redis circuit breaker."""
        if cls._instance is None:
            cls._instance = CircuitBreaker(
                name="redis",
                failure_threshold=5,  # Open after 5 failures
                recovery_timeout=30.0,  # Try again after 30 seconds
                expected_exception=(Exception,),  # Any exception
                half_open_max_calls=3,
            )
        return cls._instance
    
    @classmethod
    def reset(cls):
        """Reset circuit breaker (for testing)."""
        cls._instance = None


# Convenience decorator
async def with_circuit_breaker(
    breaker: CircuitBreaker,
    func: Callable[..., Any],
    *args,
    **kwargs
) -> Any:
    """Execute function with circuit breaker protection."""
    return await breaker.call(func, *args, **kwargs)

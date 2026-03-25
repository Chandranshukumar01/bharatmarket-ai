"""Circuit Breaker pattern implementation for fault tolerance.

Provides circuit breaker pattern to prevent cascading failures
when external services are down or degraded.

States:
- CLOSED: Normal operation, requests flow through
- OPEN: Failing fast, requests immediately rejected
- HALF_OPEN: Testing if service recovered
"""

import time
import asyncio
from functools import wraps
from typing import Optional, Type, Callable, Any


class CircuitBreaker:
    """Circuit breaker for fault tolerance.
    
    Example:
        cb = CircuitBreaker(failure_threshold=5, recovery_timeout=30)
        
        @cb
        async def call_external_api():
            return await make_request()
    """
    
    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
        expected_exception: Type[Exception] = Exception,
        half_open_max_calls: int = 1,
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception
        self.half_open_max_calls = half_open_max_calls
        
        self._failures = 0
        self._last_failure_time: Optional[float] = None
        self._state = "CLOSED"
        self._half_open_calls = 0
        self._lock = asyncio.Lock()
    
    @property
    def state(self) -> str:
        """Get current circuit state."""
        return self._state
    
    @property
    def failures(self) -> int:
        """Get current failure count."""
        return self._failures
    
    async def _can_execute(self) -> bool:
        """Check if request can be executed based on circuit state."""
        async with self._lock:
            if self._state == "CLOSED":
                return True
            
            if self._state == "OPEN":
                # Check if recovery timeout elapsed
                if self._last_failure_time and \
                   (time.time() - self._last_failure_time) >= self.recovery_timeout:
                    self._state = "HALF_OPEN"
                    self._half_open_calls = 0
                    return True
                return False
            
            if self._state == "HALF_OPEN":
                if self._half_open_calls < self.half_open_max_calls:
                    self._half_open_calls += 1
                    return True
                return False
            
            return True
    
    async def _record_success(self):
        """Record successful execution."""
        async with self._lock:
            if self._state == "HALF_OPEN":
                self._state = "CLOSED"
                self._failures = 0
                self._half_open_calls = 0
            else:
                self._failures = 0
    
    async def _record_failure(self):
        """Record failed execution."""
        async with self._lock:
            self._failures += 1
            self._last_failure_time = time.time()
            
            if self._state == "HALF_OPEN":
                self._state = "OPEN"
                self._half_open_calls = 0
            elif self._failures >= self.failure_threshold:
                self._state = "OPEN"
    
    def __call__(self, func: Callable) -> Callable:
        """Decorator to wrap function with circuit breaker."""
        @wraps(func)
        async def async_wrapper(*args, **kwargs) -> Any:
            # Check if we can execute
            can_execute = await self._can_execute()
            
            if not can_execute:
                raise CircuitBreakerOpenError(
                    f"Circuit breaker is OPEN for {func.__name__}. "
                    f"Last failure: {self._last_failure_time}"
                )
            
            try:
                result = await func(*args, **kwargs)
                await self._record_success()
                return result
                
            except self.expected_exception as e:
                await self._record_failure()
                raise
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs) -> Any:
            # For sync functions, use simple check without async lock
            if self._state == "OPEN":
                if self._last_failure_time and \
                   (time.time() - self._last_failure_time) >= self.recovery_timeout:
                    self._state = "HALF_OPEN"
                    self._half_open_calls = 0
                else:
                    raise CircuitBreakerOpenError(
                        f"Circuit breaker is OPEN for {func.__name__}"
                    )
            
            try:
                result = func(*args, **kwargs)
                # Reset on success
                if self._state == "HALF_OPEN":
                    self._state = "CLOSED"
                    self._failures = 0
                else:
                    self._failures = 0
                return result
                
            except self.expected_exception as e:
                self._failures += 1
                self._last_failure_time = time.time()
                
                if self._state == "HALF_OPEN":
                    self._state = "OPEN"
                    self._half_open_calls = 0
                elif self._failures >= self.failure_threshold:
                    self._state = "OPEN"
                
                raise
        
        # Return appropriate wrapper based on if func is async
        import inspect
        if inspect.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper


class CircuitBreakerOpenError(Exception):
    """Raised when circuit breaker is open."""
    pass


# Global circuit breaker instances for common services
_timegpt_breaker: Optional[CircuitBreaker] = None
_prediction_breaker: Optional[CircuitBreaker] = None


def get_timegpt_breaker() -> CircuitBreaker:
    """Get circuit breaker for TimeGPT API calls."""
    global _timegpt_breaker
    if _timegpt_breaker is None:
        _timegpt_breaker = CircuitBreaker(
            failure_threshold=3,
            recovery_timeout=60.0,
            expected_exception=Exception,
        )
    return _timegpt_breaker


def get_prediction_breaker() -> CircuitBreaker:
    """Get circuit breaker for prediction service calls."""
    global _prediction_breaker
    if _prediction_breaker is None:
        _prediction_breaker = CircuitBreaker(
            failure_threshold=5,
            recovery_timeout=30.0,
            expected_exception=Exception,
        )
    return _prediction_breaker

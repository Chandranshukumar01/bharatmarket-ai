"""Circuit Breaker Pattern for External Service Resilience.

Unified implementation forwarded from backend.utils.circuit_breaker.
"""

from backend.utils.circuit_breaker import (
    CircuitBreaker,
    CircuitBreakerOpen,
    CircuitState,
)

# Alias for backward compatibility if needed
CircuitBreakerOpenError = CircuitBreakerOpen

class RedisCircuitBreaker:
    """Circuit breaker specifically for Redis operations."""
    
    _instance = None
    
    @classmethod
    def get(cls) -> CircuitBreaker:
        """Get singleton Redis circuit breaker."""
        if cls._instance is None:
            cls._instance = CircuitBreaker(
                name="redis",
                failure_threshold=5,
                recovery_timeout=30.0,
                expected_exception=Exception,
                half_open_max_calls=3,
            )
        return cls._instance
    
    @classmethod
    def reset(cls):
        """Reset circuit breaker (for testing)."""
        cls._instance = None

async def with_circuit_breaker(breaker: CircuitBreaker, func, *args, **kwargs):
    """Execute function with circuit breaker protection."""
    return await breaker.call(func, *args, **kwargs)

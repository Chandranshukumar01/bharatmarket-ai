"""Circuit Breaker Pattern for Production Resilience.

Prevents cascading failures by failing fast when error threshold exceeded.
2026 CRITICAL FIX: Added to prevent backend degradation from bad requests.
"""

import asyncio
import logging
import threading
import time
from collections.abc import Callable
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)


class CircuitState(Enum):
    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Failing, reject requests
    HALF_OPEN = "half_open"  # Testing if recovered


class CircuitBreaker:
    """Circuit breaker for fault isolation.

    Pattern: After N failures, open circuit and reject requests for cooldown period.
    """

    def __init__(
        self,
        name: str,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
        half_open_max_calls: int = 3,
    ):
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.half_open_max_calls = half_open_max_calls

        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._last_failure_time: float | None = None
        self._half_open_calls = 0
        self._lock = threading.RLock()

    @property
    def state(self) -> CircuitState:
        with self._lock:
            return self._state

    def can_execute(self) -> bool:
        """Check if request can proceed."""
        with self._lock:
            if self._state == CircuitState.CLOSED:
                return True

            if self._state == CircuitState.OPEN:
                # Check if recovery timeout elapsed
                if (
                    self._last_failure_time
                    and (time.time() - self._last_failure_time) >= self.recovery_timeout
                ):
                    self._state = CircuitState.HALF_OPEN
                    self._half_open_calls = 0
                    logger.info(f"Circuit {self.name}: OPEN → HALF_OPEN")
                    return True
                return False

            if self._state == CircuitState.HALF_OPEN:
                if self._half_open_calls < self.half_open_max_calls:
                    self._half_open_calls += 1
                    return True
                return False

            return True

    def record_success(self):
        """Record successful call - resets failure counter."""
        with self._lock:
            self._failure_count = 0  # 2026 FIX: Reset on any success
            if self._state == CircuitState.HALF_OPEN:
                self._success_count += 1
                if self._success_count >= self.half_open_max_calls:
                    self._state = CircuitState.CLOSED
                    self._success_count = 0
                    logger.info(f"Circuit {self.name}: HALF_OPEN → CLOSED")

    def record_failure(self):
        """Record failed call."""
        with self._lock:
            self._failure_count += 1
            self._last_failure_time = time.time()

            if self._state == CircuitState.HALF_OPEN:
                self._state = CircuitState.OPEN
                logger.warning(f"Circuit {self.name}: HALF_OPEN → OPEN")
            elif (
                self._state == CircuitState.CLOSED and self._failure_count >= self.failure_threshold
            ):
                self._state = CircuitState.OPEN
                logger.error(f"Circuit {self.name}: CLOSED → OPEN ({self._failure_count} failures)")

    async def call(self, func: Callable, *args, **kwargs) -> Any:
        """Execute function with circuit breaker protection."""
        if not self.can_execute():
            raise CircuitBreakerOpen(f"Circuit {self.name} is OPEN")

        try:
            result = (
                await func(*args, **kwargs)
                if asyncio.iscoroutinefunction(func)
                else func(*args, **kwargs)
            )
            self.record_success()
            return result
        except Exception:
            self.record_failure()
            raise


class CircuitBreakerOpen(Exception):
    """Exception raised when circuit breaker is open."""

    pass


# Global circuit breakers for critical services
# Phase 2C FIX: Moderate thresholds for chaos resilience.
# 3 failures was too strict and caused immediate circuit open during failover.
# 10 failures allows transient chaos-induced errors without total blackout.
# 15s recovery allows faster healing than 30s but not too aggressive.
campaign_circuit = CircuitBreaker(
    name="campaign_generation",
    failure_threshold=10,  # Allow more failures during chaos failover
    recovery_timeout=15.0,  # 15s probe window
)

validation_circuit = CircuitBreaker(
    name="input_validation",
    failure_threshold=10,
    recovery_timeout=15.0,
)

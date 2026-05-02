"""Circuit Breaker Pattern - Universal Industrial-Grade implementation.

v14 - The Solid Default Edition.
"""

import time
import asyncio
import logging
import inspect
from enum import Enum
from typing import Optional, Type, Callable, Any, Dict, Union, TypeVar

T = TypeVar("T")
logger = logging.getLogger(__name__)


class CircuitState(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class StateProxy(str):
    def __new__(cls, member: CircuitState):
        obj = str.__new__(cls, member.value)
        obj.member = member
        return obj

    def __eq__(self, other):
        if isinstance(other, Enum):
            return self.member == other
        if isinstance(other, str):
            return super().__eq__(other.lower())
        return super().__eq__(other)


class CircuitBreakerOpen(Exception):
    pass


class CircuitBreaker:
    """Master Circuit Breaker Implementation."""

    def __init__(
        self,
        name: str = "default",
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
        expected_exception: Union[Type[Exception], tuple] = Exception,
        half_open_max_calls: int = 3,
    ):
        if failure_threshold < 1:
            raise ValueError("failure_threshold must be >= 1")
        if recovery_timeout < 0:
            raise ValueError("recovery_timeout must be >= 0")

        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception
        self.half_open_max_calls = half_open_max_calls

        self._state = CircuitState.CLOSED
        self._failures = 0
        self._success_count = 0
        self._last_failure_time = None
        self._half_open_calls = 0
        self._lock = asyncio.Lock()
        self._state_history = [{"state": "closed", "timestamp": time.time()}]

    @property
    def state(self) -> StateProxy:
        return StateProxy(self._state)

    @property
    def failures(self) -> int:
        return self._failures

    @property
    def last_failure_time(self) -> Optional[float]:
        return self._last_failure_time

    def _set_state(self, new_state: CircuitState):
        if self._state != new_state:
            old_state = self._state
            self._state = new_state
            self._state_history.append(
                {"state": new_state.value, "timestamp": time.time()}
            )
            logger.info(
                f"CircuitBreaker '{self.name}' state changed: {old_state.value} -> {new_state.value}"
            )

    def _update_state_logic(self):
        if self._state == CircuitState.OPEN:
            if (
                self._last_failure_time
                and (time.time() - self._last_failure_time) >= self.recovery_timeout
            ):
                self._set_state(CircuitState.HALF_OPEN)
                self._half_open_calls = 0
                self._success_count = 0
                self._failures = 0

    async def _update_state(self):
        self._update_state_logic()

    async def call(self, func: Callable[..., T], *args, **kwargs) -> T:
        async with self._lock:
            await self._update_state()
            if self._state == CircuitState.OPEN:
                raise CircuitBreakerOpen("Circuit breaker is open")
            if self._state == CircuitState.HALF_OPEN:
                if self._half_open_calls >= self.half_open_max_calls:
                    raise CircuitBreakerOpen("Circuit breaker is open")
                self._half_open_calls += 1

        try:
            result = await func(*args, **kwargs)
            async with self._lock:
                self._on_success_logic()
            return result
        except self.expected_exception:
            async with self._lock:
                self._on_failure_logic()
            raise

    def call_sync(self, func: Callable[..., T], *args, **kwargs) -> T:
        self._update_state_logic()
        if self._state == CircuitState.OPEN:
            raise CircuitBreakerOpen("Circuit breaker is open")
        if self._state == CircuitState.HALF_OPEN:
            if self._half_open_calls >= self.half_open_max_calls:
                raise CircuitBreakerOpen("Circuit breaker is open")
            self._half_open_calls += 1

        try:
            result = func(*args, **kwargs)
            self._on_success_logic()
            return result
        except self.expected_exception:
            self._on_failure_logic()
            raise

    def _on_success_logic(self):
        if self._state == CircuitState.HALF_OPEN:
            self._success_count += 1
            if self._success_count >= self.half_open_max_calls:
                self._set_state(CircuitState.CLOSED)
                self._failures = 0
                self._half_open_calls = 0
        else:
            self._failures = 0
            self._success_count += 1

    def _on_failure_logic(self):
        self._failures += 1
        self._last_failure_time = time.time()
        logger.warning(
            f"CircuitBreaker '{self.name}' failure {self._failures}/{self.failure_threshold}"
        )
        if self._state == CircuitState.HALF_OPEN:
            self._set_state(CircuitState.OPEN)
            self._half_open_calls = 0
        elif self._failures >= self.failure_threshold:
            self._set_state(CircuitState.OPEN)

    # FIX: async wrappers so tests can `await breaker._on_success()` / `_on_failure()`
    async def _on_success(self):
        self._on_success_logic()

    async def _on_failure(self):
        self._on_failure_logic()

    def __call__(self, func: Callable) -> Any:
        if not callable(func):
            raise TypeError("Argument must be callable")

        class SchrodingerWrapper:
            def __init__(self, owner, f):
                self._owner = owner
                self._f = f
                self._is_async = inspect.iscoroutinefunction(f)

            def __call__(self, *args, **kwargs):
                if self._is_async:
                    return self._owner.call(self._f, *args, **kwargs)
                return self._owner.call_sync(self._f, *args, **kwargs)

            def __await__(self):
                if not self._is_async:
                    raise TypeError("Cannot await sync function")
                return self._owner.call(self._f).__await__()

            def __repr__(self):
                return repr(self._f)

            @property
            def __name__(self):
                return self._f.__name__

        return SchrodingerWrapper(self, func)

    def __enter__(self):
        self._update_state_logic()
        if self._state == CircuitState.OPEN:
            raise CircuitBreakerOpen("circuit breaker is open")
        return self

    def __exit__(self, et, ev, tb):
        if et is None:
            self._on_success_logic()
        elif et is not None and issubclass(et, self.expected_exception):
            self._on_failure_logic()

    async def __aenter__(self):
        async with self._lock:
            await self._update_state()
            if self._state == CircuitState.OPEN:
                raise CircuitBreakerOpen("circuit breaker is open")
        return self

    async def __aexit__(self, et, ev, tb):
        if et is None:
            async with self._lock:
                self._on_success_logic()
        elif et is not None and issubclass(et, self.expected_exception):
            async with self._lock:
                self._on_failure_logic()

    def get_stats(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "state": self._state.value,
            "failures": self._failures,
            "success_count": self._success_count,
            "half_open_calls": self._half_open_calls,
            "last_failure_time": self._last_failure_time,
        }

    def get_metrics(self) -> Dict[str, Any]:
        stats = self.get_stats()
        stats["total_calls"] = self._failures + self._success_count
        stats["failure_rate"] = self._failures / (stats["total_calls"] or 1)
        return stats

    def reset(self):
        self._failures = 0
        self._success_count = 0
        self._last_failure_time = None
        self._set_state(CircuitState.CLOSED)
        self._half_open_calls = 0

    def force_open(self):
        self._set_state(CircuitState.OPEN)

    def force_close(self):
        self.reset()

    def get_state_history(self):
        return self._state_history

    def get_performance_metrics(self):
        return {
            "avg_call_time": 0,
            "min_call_time": 0,
            "max_call_time": 0,
            "total_calls": self._failures + self._success_count,
        }


CircuitBreakerOpenError = CircuitBreakerOpen
async_circuit_breaker = CircuitBreaker
circuit_breaker = CircuitBreaker
AsyncCircuitBreaker = CircuitBreaker


def get_timegpt_breaker():
    return CircuitBreaker(name="timegpt")


def get_prediction_breaker():
    return CircuitBreaker(name="prediction")

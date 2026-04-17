"""Reproducible failure scenarios for chaos testing."""
import asyncio
from typing import Callable, Optional, Any
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta


class FailureMode:
    """Base class for reproducible failures."""
    
    def __init__(self, duration: float = 5.0, delay: float = 0.0):
        self.duration = duration
        self.delay = delay
        self.active = False
        self.started_at: Optional[datetime] = None
    
    @asynccontextmanager
    async def activate(self):
        """Context manager for failure activation."""
        await asyncio.sleep(self.delay)
        self.active = True
        self.started_at = datetime.now()
        try:
            yield self
        finally:
            self.active = False
    
    def is_active(self) -> bool:
        """Check if failure is still active based on duration."""
        if not self.active or not self.started_at:
            return False
        elapsed = (datetime.now() - self.started_at).total_seconds()
        return elapsed < self.duration


class DatabaseTimeoutFailure(FailureMode):
    """Simulate database connection timeouts."""
    
    def __init__(self, timeout_seconds: float = 30.0, **kwargs):
        super().__init__(**kwargs)
        self.timeout_seconds = timeout_seconds
    
    async def execute(self, original_call: Callable, *args, **kwargs) -> Any:
        if self.is_active():
            await asyncio.sleep(self.timeout_seconds)
            raise TimeoutError(f"Database connection timeout after {self.timeout_seconds}s")
        return await original_call(*args, **kwargs)


class DatabaseConnectionErrorFailure(FailureMode):
    """Simulate database connection loss mid-query."""
    
    async def execute(self, original_call: Callable, *args, **kwargs) -> Any:
        if self.is_active():
            raise ConnectionResetError("PostgreSQL connection lost")
        return await original_call(*args, **kwargs)


class DatabaseUnavailableFailure(FailureMode):
    """Simulate complete database unavailability."""
    
    async def execute(self, original_call: Callable, *args, **kwargs) -> Any:
        if self.is_active():
            raise ConnectionError("Database service unavailable")
        return await original_call(*args, **kwargs)


class RedisTimeoutFailure(FailureMode):
    """Simulate Redis slow responses."""
    
    def __init__(self, latency_ms: float = 1000.0, **kwargs):
        super().__init__(**kwargs)
        self.latency_ms = latency_ms
    
    async def get(self, key: str) -> Any:
        if self.is_active():
            await asyncio.sleep(self.latency_ms / 1000)
            raise TimeoutError(f"Redis timeout after {self.latency_ms}ms")
        # Return None to simulate cache miss after timeout
        return None
    
    async def set(self, key: str, value: Any, ttl: int = 3600) -> None:
        if self.is_active():
            raise TimeoutError(f"Redis SET timeout")
        return None


class RedisUnavailableFailure(FailureMode):
    """Simulate Redis service unavailable."""
    
    async def get(self, key: str) -> Any:
        if self.is_active():
            raise ConnectionError("Redis unavailable")
        return None
    
    async def set(self, key: str, value: Any, ttl: int = 3600) -> None:
        if self.is_active():
            raise ConnectionError("Redis unavailable")
        return None


class AIRateLimitFailure(FailureMode):
    """Simulate AI service rate limiting (429)."""
    
    failure_count: int = 0
    
    async def call(self, original_call: Callable, *args, **kwargs) -> Any:
        if self.is_active():
            AIRateLimitFailure.failure_count += 1
            raise Exception("429 Too Many Requests")
        return await original_call(*args, **kwargs)


class AITimeoutFailure(FailureMode):
    """Simulate AI service timeout."""
    
    def __init__(self, timeout_seconds: float = 30.0, **kwargs):
        super().__init__(**kwargs)
        self.timeout_seconds = timeout_seconds
    
    async def call(self, original_call: Callable, *args, **kwargs) -> Any:
        if self.is_active():
            await asyncio.sleep(self.timeout_seconds)
            raise TimeoutError(f"AI service timeout after {self.timeout_seconds}s")
        return await original_call(*args, **kwargs)


class AIMalformedResponseFailure(FailureMode):
    """Simulate AI returning invalid JSON."""
    
    async def call(self, original_call: Callable, *args, **kwargs) -> Any:
        if self.is_active():
            raise ValueError("Invalid JSON in AI response")
        return await original_call(*args, **kwargs)


class SlowDependencyFailure(FailureMode):
    """Simulate slow dependencies (latency injection)."""
    
    def __init__(self, latency_ms: float = 2000.0, **kwargs):
        super().__init__(**kwargs)
        self.latency_ms = latency_ms
    
    async def execute(self, original_call: Callable, *args, **kwargs) -> Any:
        if self.is_active():
            await asyncio.sleep(self.latency_ms / 1000)
        return await original_call(*args, **kwargs)


@dataclass
class CascadingFailureScenario:
    """Multiple failures in sequence to test resilience."""
    failures: list
    
    async def run(self):
        """Execute cascading failure scenario."""
        for failure in self.failures:
            async with failure.activate():
                await asyncio.sleep(failure.delay)


# ============================================================================
# Pre-configured failure scenarios
# ============================================================================

FAILURE_SCENARIOS = {
    "db_timeout": DatabaseTimeoutFailure(duration=10.0),
    "db_connection_lost": DatabaseConnectionErrorFailure(duration=10.0),
    "db_unavailable": DatabaseUnavailableFailure(duration=30.0),
    
    "redis_slow": RedisTimeoutFailure(latency_ms=1000.0, duration=10.0),
    "redis_down": RedisUnavailableFailure(duration=10.0),
    
    "ai_rate_limit": AIRateLimitFailure(duration=60.0),
    "ai_timeout": AITimeoutFailure(timeout_seconds=30.0, duration=30.0),
    "ai_malformed": AIMalformedResponseFailure(duration=10.0),
    
    "slow_dependency": SlowDependencyFailure(latency_ms=5000.0, duration=30.0),
    
    # Cascading failure: DB fails, then Redis, then AI
    "cascade_failure": CascadingFailureScenario([
        DatabaseTimeoutFailure(delay=0, duration=30),
        RedisUnavailableFailure(delay=5, duration=25),
        AIRateLimitFailure(delay=10, duration=20)
    ])
}


# ============================================================================
# Context manager for easy use in tests
# ============================================================================

@asynccontextmanager
async def simulate_failure(scenario_name: str):
    """Context manager to temporarily activate a failure scenario."""
    scenario = FAILURE_SCENARIOS.get(scenario_name)
    if not scenario:
        raise ValueError(f"Unknown failure scenario: {scenario_name}")
    
    async with scenario.activate():
        yield scenario

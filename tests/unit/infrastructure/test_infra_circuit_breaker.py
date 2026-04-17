"""Tests for circuit_breaker.py (backend/infrastructure/circuit_breaker.py).

Circuit Breaker Pattern for External Service Resilience tests.
"""
import pytest
import asyncio
from unittest.mock import MagicMock, AsyncMock

from backend.infrastructure.circuit_breaker import (
    CircuitState,
    CircuitBreaker,
    CircuitBreakerOpen,
    RedisCircuitBreaker,
)


@pytest.mark.unit
def test_circuit_state_enum():
    """Test CircuitState enum values."""
    assert CircuitState.CLOSED.value == "closed"
    assert CircuitState.OPEN.value == "open"
    assert CircuitState.HALF_OPEN.value == "half_open"


@pytest.mark.unit
def test_circuit_breaker_init():
    """Test CircuitBreaker initialization."""
    breaker = CircuitBreaker(
        name="test_breaker",
        failure_threshold=3,
        recovery_timeout=10.0
    )
    
    assert breaker.name == "test_breaker"
    assert breaker.failure_threshold == 3
    assert breaker.recovery_timeout == 10.0
    assert breaker.state == CircuitState.CLOSED


@pytest.mark.unit
def test_circuit_breaker_init_defaults():
    """Test CircuitBreaker with default values."""
    breaker = CircuitBreaker(name="default_breaker")
    
    assert breaker.failure_threshold == 5  # Default
    assert breaker.recovery_timeout == 30.0  # Default
    assert breaker.state == CircuitState.CLOSED


@pytest.mark.unit
@pytest.mark.asyncio
async def test_call_success():
    """Test successful function call through circuit breaker."""
    breaker = CircuitBreaker(name="test")
    
    async def success_func():
        return "success"
    
    result = await breaker(success_func)
    assert result == "success"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_call_failure():
    """Test failed function call through circuit breaker."""
    breaker = CircuitBreaker(name="test")
    
    async def fail_func():
        raise ValueError("Test error")
    
    with pytest.raises(ValueError):
        await breaker(fail_func)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_circuit_opens_after_failures():
    """Test circuit opens after failure threshold."""
    breaker = CircuitBreaker(name="test", failure_threshold=2)
    
    async def fail_func():
        raise ValueError("Test error")
    
    # First failure
    with pytest.raises(ValueError):
        await breaker(fail_func)
    
    # Second failure - should open circuit
    with pytest.raises(ValueError):
        await breaker(fail_func)
    
    assert breaker.state == CircuitState.OPEN


@pytest.mark.unit
@pytest.mark.asyncio
async def test_open_circuit_raises_exception():
    """Test that open circuit raises CircuitBreakerOpen."""
    breaker = CircuitBreaker(name="test", failure_threshold=1)
    
    async def fail_func():
        raise ValueError("Test error")
    
    # Open the circuit
    with pytest.raises(ValueError):
        await breaker(fail_func)
    
    # Next call should raise CircuitBreakerOpen
    async def any_func():
        return "result"
    
    with pytest.raises(CircuitBreakerOpen):
        await breaker(any_func)


@pytest.mark.unit
def test_get_stats_circuit_breaker():
    """Test getting circuit breaker statistics."""
    breaker = CircuitBreaker(name="test_stats")
    
    stats = breaker.get_stats()
    
    assert isinstance(stats, dict)
    assert stats["name"] == "test_stats"
    assert stats["state"] == "closed"
    assert "failures" in stats
    assert "success_count" in stats


@pytest.mark.unit
def test_redis_circuit_breaker_singleton():
    """Test RedisCircuitBreaker is a singleton."""
    breaker1 = RedisCircuitBreaker.get()
    breaker2 = RedisCircuitBreaker.get()
    
    assert breaker1 is breaker2


@pytest.mark.unit
def test_redis_circuit_breaker_reset():
    """Test RedisCircuitBreaker reset."""
    # Get initial instance
    breaker1 = RedisCircuitBreaker.get()
    
    # Reset
    RedisCircuitBreaker.reset()
    
    # Get new instance
    breaker2 = RedisCircuitBreaker.get()
    
    # Should be different after reset
    assert breaker1 is not breaker2


@pytest.mark.unit
@pytest.mark.asyncio
async def test_on_success_increments_count():
    """Test _on_success increments success count in HALF_OPEN state."""
    breaker = CircuitBreaker(name="test")
    
    # Set state to HALF_OPEN for success count to increment
    breaker._state = CircuitState.HALF_OPEN
    initial = breaker._success_count
    await breaker._on_success()
    
    assert breaker._success_count == initial + 1


@pytest.mark.unit
@pytest.mark.asyncio
async def test_on_failure_increments_count():
    """Test _on_failure increments failure count."""
    breaker = CircuitBreaker(name="test")
    
    initial = breaker._failures
    await breaker._on_failure()
    
    assert breaker._failures == initial + 1


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.real_sleep
async def test_update_state_open_to_half_open():
    """Test circuit transitions from OPEN to HALF_OPEN after timeout."""
    breaker = CircuitBreaker(name="test", failure_threshold=1, recovery_timeout=0.1)
    
    async def fail_func():
        raise ValueError("Test error")
    
    # Open the circuit
    with pytest.raises(ValueError):
        await breaker(fail_func)
    
    assert breaker.state == CircuitState.OPEN
    
    # Wait for recovery timeout
    await asyncio.sleep(0.15)
    
    # Update state should transition to half_open
    await breaker._update_state()
    
    assert breaker.state == CircuitState.HALF_OPEN

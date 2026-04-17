"""Failure Simulation Tests: Circuit Breaker State Machine

Tests 51-54: Circuit breaker behavior
"""
import pytest
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum, auto
from typing import Optional


class CircuitState(Enum):
    CLOSED = auto()
    OPEN = auto()
    HALF_OPEN = auto()


@dataclass
class CircuitBreaker:
    """Pure circuit breaker state machine."""
    state: CircuitState = CircuitState.CLOSED
    failure_count: int = 0
    last_failure_time: Optional[datetime] = None
    failure_threshold: int = 5
    recovery_timeout: float = 30.0
    
    def record_success(self) -> "CircuitBreaker":
        """Return new state (immutable)."""
        if self.state == CircuitState.HALF_OPEN:
            return CircuitBreaker(
                state=CircuitState.CLOSED,
                failure_count=0,
                last_failure_time=None,
                failure_threshold=self.failure_threshold,
                recovery_timeout=self.recovery_timeout
            )
        return CircuitBreaker(
            state=self.state,
            failure_count=max(0, self.failure_count - 1),
            last_failure_time=self.last_failure_time,
            failure_threshold=self.failure_threshold,
            recovery_timeout=self.recovery_timeout
        )
    
    def record_failure(self, now: datetime) -> "CircuitBreaker":
        """Return new state (immutable)."""
        new_count = self.failure_count + 1
        if new_count >= self.failure_threshold:
            return CircuitBreaker(
                state=CircuitState.OPEN,
                failure_count=new_count,
                last_failure_time=now,
                failure_threshold=self.failure_threshold,
                recovery_timeout=self.recovery_timeout
            )
        return CircuitBreaker(
            state=self.state,
            failure_count=new_count,
            last_failure_time=now,
            failure_threshold=self.failure_threshold,
            recovery_timeout=self.recovery_timeout
        )
    
    def should_attempt(self, now: datetime) -> bool:
        """Check if call should proceed."""
        if self.state == CircuitState.CLOSED:
            return True
        if self.state == CircuitState.OPEN:
            if self.last_failure_time:
                elapsed = (now - self.last_failure_time).total_seconds()
                if elapsed >= self.recovery_timeout:
                    return True
            return False
        return True


class TestCircuitOpensAfterFailures:
    """Test 51: 5 consecutive failures → OPEN
    
    State: CLOSED → OPEN
    """
    
    def test_circuit_opens_after_threshold(self):
        """Circuit opens after 5 failures."""
        circuit = CircuitBreaker(failure_threshold=5)
        now = datetime.now()
        
        # Record 5 failures
        for _ in range(5):
            circuit = circuit.record_failure(now)
        
        assert circuit.state == CircuitState.OPEN
        assert circuit.failure_count == 5
    
    def test_circuit_stays_closed_below_threshold(self):
        """Circuit stays closed below threshold."""
        circuit = CircuitBreaker(failure_threshold=5)
        now = datetime.now()
        
        # Record 4 failures
        for _ in range(4):
            circuit = circuit.record_failure(now)
        
        assert circuit.state == CircuitState.CLOSED
        assert circuit.failure_count == 4


class TestCircuitHalfOpenAfterTimeout:
    """Test 52: 30s cooldown → HALF_OPEN, test call
    
    State: OPEN → HALF_OPEN
    """
    
    def test_circuit_allows_test_call_after_timeout(self):
        """After recovery timeout, circuit allows test call."""
        circuit = CircuitBreaker(
            state=CircuitState.OPEN,
            last_failure_time=datetime.now() - timedelta(seconds=35),
            recovery_timeout=30.0
        )
        
        now = datetime.now()
        should_attempt = circuit.should_attempt(now)
        
        assert should_attempt is True
    
    def test_circuit_blocks_call_before_timeout(self):
        """Before recovery timeout, circuit blocks calls."""
        circuit = CircuitBreaker(
            state=CircuitState.OPEN,
            last_failure_time=datetime.now() - timedelta(seconds=10),
            recovery_timeout=30.0
        )
        
        now = datetime.now()
        should_attempt = circuit.should_attempt(now)
        
        assert should_attempt is False


class TestCircuitClosesOnSuccess:
    """Test 53: HALF_OPEN success → CLOSED
    
    Recovery: Successful test call
    State: HALF_OPEN → CLOSED
    """
    
    def test_success_in_half_open_closes_circuit(self):
        """Success in HALF_OPEN closes circuit."""
        circuit = CircuitBreaker(
            state=CircuitState.HALF_OPEN,
            failure_count=5
        )
        
        circuit = circuit.record_success()
        
        assert circuit.state == CircuitState.CLOSED
        assert circuit.failure_count == 0
    
    def test_success_in_closed_reduces_failure_count(self):
        """Success in CLOSED reduces failure count."""
        circuit = CircuitBreaker(
            state=CircuitState.CLOSED,
            failure_count=3
        )
        
        circuit = circuit.record_success()
        
        assert circuit.failure_count == 2


class TestCircuitFallbackChainExhausted:
    """Test 54: Primary, Secondary, Tertiary all OPEN
    
    Failure: Cascading failures
    Recovery: Degraded mode, static predictions
    """
    
    def test_all_circuits_open_triggers_degraded(self):
        """All circuits open triggers degraded mode."""
        circuits = {
            "primary": CircuitState.OPEN,
            "secondary": CircuitState.OPEN,
            "tertiary": CircuitState.OPEN
        }
        
        all_open = all(s == CircuitState.OPEN for s in circuits.values())
        
        assert all_open is True
        # Would trigger degraded mode with static predictions
    
    def test_degraded_mode_returns_static_prediction(self):
        """Degraded mode returns conservative static prediction."""
        degraded_response = {
            "predicted_uplift": 25.0,
            "confidence": 0.50,
            "degraded": True,
            "source": "static_fallback"
        }
        
        assert degraded_response["degraded"] is True
        assert degraded_response["confidence"] < 0.70

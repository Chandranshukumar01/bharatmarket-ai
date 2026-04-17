"""Observability assertions for testing system behavior.

Not just outputs - test traces, metrics, logs, circuit breaker states.
"""
from typing import Dict, List, Any, Optional
from contextlib import contextmanager
from dataclasses import dataclass
import time


@dataclass
class CapturedMetrics:
    """Metrics captured during test execution."""
    p50_latency: float = 0
    p95_latency: float = 0
    p99_latency: float = 0
    error_rate: float = 0
    request_count: int = 0
    degradation_level: str = "FULL"


@dataclass
class CapturedLog:
    """Single log entry."""
    level: str
    msg: str
    context: Dict[str, Any]


class ObservabilityCapture:
    """Captures metrics, logs, traces during test execution."""
    
    def __init__(self):
        self.metrics = CapturedMetrics()
        self.logs: List[CapturedLog] = []
        self.traces: List[Dict] = []
        self.circuit_states: Dict[str, str] = {}
        self.fallbacks_used: List[str] = []
        self.retries: int = 0
    
    def record_metric(self, name: str, value: float):
        """Record a metric."""
        if name == "latency":
            # Track for percentile calculation
            if not hasattr(self, '_latencies'):
                self._latencies = []
            self._latencies.append(value)
    
    def record_log(self, level: str, msg: str, **context):
        """Record a log entry."""
        self.logs.append(CapturedLog(level=level, msg=msg, context=context))
        
        # Track specific events
        if "fallback" in msg.lower():
            self.fallbacks_used.append(msg)
        if "retry" in msg.lower():
            self.retries += 1
    
    def record_circuit_state(self, service: str, state: str):
        """Record circuit breaker state."""
        self.circuit_states[service] = state
    
    def finalize_metrics(self):
        """Calculate final metrics from recorded data."""
        if hasattr(self, '_latencies') and self._latencies:
            sorted_lat = sorted(self._latencies)
            n = len(sorted_lat)
            self.metrics.p50_latency = sorted_lat[int(n * 0.5)]
            self.metrics.p95_latency = sorted_lat[int(n * 0.95)]
            self.metrics.p99_latency = sorted_lat[int(n * 0.99)]
    
    # Assertions
    def assert_slo_compliance(self, max_latency_ms: float, max_error_rate: float):
        """Assert SLO compliance."""
        self.finalize_metrics()
        
        assert self.metrics.p99_latency < max_latency_ms, (
            f"🚨 SLO Violation: p99 latency {self.metrics.p99_latency:.1f}ms "
            f"exceeds {max_latency_ms}ms"
        )
        assert self.metrics.error_rate < max_error_rate, (
            f"🚨 SLO Violation: Error rate {self.metrics.error_rate:.2%} "
            f"exceeds {max_error_rate:.2%}"
        )
    
    def assert_circuit_breaker_state(self, service: str, expected_state: str):
        """Assert circuit breaker in expected state."""
        actual_state = self.circuit_states.get(service, "UNKNOWN")
        assert actual_state == expected_state, (
            f"🚨 Circuit breaker state mismatch: {service}\n"
            f"Expected: {expected_state}, Actual: {actual_state}"
        )
    
    def assert_fallback_used(self, fallback_type: str):
        """Assert specific fallback was used."""
        matching = [f for f in self.fallbacks_used if fallback_type in f.lower()]
        assert len(matching) > 0, (
            f"🚨 Fallback not used: {fallback_type}\n"
            f"Fallbacks used: {self.fallbacks_used}"
        )
    
    def assert_no_fallback(self):
        """Assert no fallback was used (normal path)."""
        assert len(self.fallbacks_used) == 0, (
            f"🚨 Unexpected fallback used: {self.fallbacks_used}"
        )
    
    def assert_retry_count(self, expected: int):
        """Assert specific retry count."""
        assert self.retries == expected, (
            f"🚨 Retry count mismatch: expected {expected}, actual {self.retries}"
        )
    
    def assert_log_contains(self, level: Optional[str], msg_contains: str):
        """Assert log message was captured."""
        for log in self.logs:
            if level and log.level != level:
                continue
            if msg_contains.lower() in log.msg.lower():
                return True
        
        raise AssertionError(
            f"🚨 Log not found: level={level}, msg_contains='{msg_contains}'\n"
            f"Captured logs: {[(l.level, l.msg) for l in self.logs[:10]]}"
        )
    
    def assert_degradation_level(self, expected_level: str):
        """Assert system degraded to specific level."""
        assert self.metrics.degradation_level == expected_level, (
            f"🚨 Degradation level mismatch:\n"
            f"Expected: {expected_level}, Actual: {self.metrics.degradation_level}"
        )


@contextmanager
def capture_observability():
    """Context manager for capturing observability during tests.
    
    Usage:
        with capture_observability() as obs:
            result = orchestrate_prediction(...)
        
        # Assert outputs
        assert result["prediction"] > 0
        
        # Assert system behavior
        obs.assert_circuit_breaker_state("postgresql", "OPEN")
        obs.assert_fallback_used("cached_prediction")
        obs.assert_slo_compliance(max_latency_ms=500, max_error_rate=0.001)
    """
    capture = ObservabilityCapture()
    
    # Monkey-patch logging/metrics during test
    import logging
    original_info = logging.info
    original_warning = logging.warning
    original_error = logging.error
    
    def patched_info(msg, *args, **kwargs):
        capture.record_log("info", msg, **kwargs)
        return original_info(msg, *args, **kwargs)
    
    def patched_warning(msg, *args, **kwargs):
        capture.record_log("warning", msg, **kwargs)
        return original_warning(msg, *args, **kwargs)
    
    def patched_error(msg, *args, **kwargs):
        capture.record_log("error", msg, **kwargs)
        return original_error(msg, *args, **kwargs)
    
    logging.info = patched_info
    logging.warning = patched_warning
    logging.error = patched_error
    
    try:
        yield capture
    finally:
        # Restore
        logging.info = original_info
        logging.warning = original_warning
        logging.error = original_error
        capture.finalize_metrics()

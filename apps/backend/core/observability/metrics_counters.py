"""In-memory metrics counters for production observability.

2026 P1 UPGRADE: Real-time metrics without external dependencies.
Replace with Prometheus/OpenTelemetry later.
"""

import time
import threading
from typing import Dict, Any, Optional
from dataclasses import dataclass, field
from collections import defaultdict


@dataclass
class MetricCounter:
    """Thread-safe counter with optional labels."""
    count: int = 0
    last_updated: float = field(default_factory=time.time)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    
    def increment(self, value: int = 1):
        with self._lock:
            self.count += value
            self.last_updated = time.time()
    
    def get(self) -> int:
        with self._lock:
            return self.count


@dataclass
class MetricHistogram:
    """Thread-safe histogram for latency/values."""
    values: list = field(default_factory=list)
    max_size: int = 1000
    _lock: threading.Lock = field(default_factory=threading.Lock)
    
    def record(self, value: float):
        with self._lock:
            self.values.append(value)
            # Keep only recent values to prevent memory bloat
            if len(self.values) > self.max_size:
                self.values = self.values[-self.max_size:]
    
    def stats(self) -> Dict[str, float]:
        with self._lock:
            if not self.values:
                return {'count': 0, 'min': 0, 'max': 0, 'avg': 0, 'p95': 0}
            
            sorted_vals = sorted(self.values)
            n = len(sorted_vals)
            
            return {
                'count': n,
                'min': sorted_vals[0],
                'max': sorted_vals[-1],
                'avg': sum(sorted_vals) / n,
                'p95': sorted_vals[int(n * 0.95)] if n > 1 else sorted_vals[0],
            }


class MetricsRegistry:
    """Central registry for all application metrics."""
    
    def __init__(self):
        self._counters: Dict[str, MetricCounter] = {}
        self._histograms: Dict[str, MetricHistogram] = {}
        self._lock = threading.Lock()
    
    def counter(self, name: str) -> MetricCounter:
        """Get or create a counter."""
        with self._lock:
            if name not in self._counters:
                self._counters[name] = MetricCounter()
            return self._counters[name]
    
    def histogram(self, name: str) -> MetricHistogram:
        """Get or create a histogram."""
        with self._lock:
            if name not in self._histograms:
                self._histograms[name] = MetricHistogram()
            return self._histograms[name]
    
    def get_all_metrics(self) -> Dict[str, Any]:
        """Get snapshot of all metrics."""
        with self._lock:
            return {
                'counters': {
                    name: {'count': counter.get(), 'last_updated': counter.last_updated}
                    for name, counter in self._counters.items()
                },
                'histograms': {
                    name: hist.stats()
                    for name, hist in self._histograms.items()
                },
                'timestamp': time.time(),
            }
    
    def reset(self):
        """Reset all metrics (for testing)."""
        with self._lock:
            self._counters.clear()
            self._histograms.clear()


# Global registry instance
metrics = MetricsRegistry()


# Convenience functions for common metric patterns

def record_request(path: str, method: str, status_code: int, latency_ms: float):
    """Record API request metrics."""
    # Counter by status code
    metrics.counter(f'requests_total').increment()
    metrics.counter(f'requests_by_status_{status_code}').increment()
    metrics.counter(f'requests_by_path_{method}_{path}').increment()
    
    # Latency histogram
    metrics.histogram('request_latency_ms').record(latency_ms)
    metrics.histogram(f'request_latency_by_path_{method}_{path}').record(latency_ms)


def record_campaign_generation(success: bool, latency_ms: float):
    """Record campaign generation metrics."""
    if success:
        metrics.counter('campaign_generation_success').increment()
    else:
        metrics.counter('campaign_generation_failure').increment()
    
    metrics.histogram('campaign_generation_latency_ms').record(latency_ms)


def record_circuit_breaker_state(circuit_name: str, state: str):
    """Record circuit breaker state changes."""
    metrics.counter(f'circuit_breaker_{circuit_name}_state_{state}').increment()


def record_retry_attempt(operation: str, attempt: int):
    """Record retry attempts."""
    metrics.counter(f'retry_attempts_{operation}').increment()
    metrics.counter(f'retry_attempts_{operation}_attempt_{attempt}').increment()


def record_validation_error(field: str, error_type: str):
    """Record validation errors."""
    metrics.counter('validation_errors_total').increment()
    metrics.counter(f'validation_errors_{field}').increment()
    metrics.counter(f'validation_errors_{field}_{error_type}').increment()


def record_timeout(operation: str):
    """Record timeout events."""
    metrics.counter('timeouts_total').increment()
    metrics.counter(f'timeouts_{operation}').increment()


def record_semaphore_wait(operation: str, wait_time_ms: float):
    """Record semaphore wait times."""
    metrics.histogram(f'semaphore_wait_{operation}').record(wait_time_ms)


def get_metrics_snapshot() -> Dict[str, Any]:
    """Get current metrics snapshot for health/status endpoints."""
    return metrics.get_all_metrics()

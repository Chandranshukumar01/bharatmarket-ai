"""Observability and metrics collection for BharatMarket AI.

Phase 5: Production Readiness - Metrics Instrumentation
Collects and exports metrics for circuit breaker, cache, and system performance.
"""

import time
import logging
from typing import Dict, Any, Optional
from contextlib import contextmanager
from dataclasses import dataclass, field
from collections import deque

logger = logging.getLogger(__name__)


@dataclass
class MetricsSnapshot:
    """Snapshot of system metrics at a point in time."""
    timestamp: float
    circuit_breaker: Dict[str, Any] = field(default_factory=dict)
    cache: Dict[str, Any] = field(default_factory=dict)
    system: Dict[str, Any] = field(default_factory=dict)


class MetricsCollector:
    """Centralized metrics collection for production observability."""
    
    def __init__(self, max_history: int = 1000):
        self._max_history = max_history
        self._snapshots: deque = deque(maxlen=max_history)
        
        # Circuit breaker metrics
        self.circuit_state_transitions = 0
        self.circuit_failures = 0
        self.circuit_recoveries = 0
        self.circuit_rejections = 0
        
        # Cache metrics
        self.cache_hits = 0
        self.cache_misses = 0
        self.cache_evictions = 0
        self.cache_hit_rate_window: deque = deque(maxlen=100)
        
        # System metrics
        self.request_latencies: deque = deque(maxlen=1000)
        self.error_count = 0
        self.request_count = 0
        
    def record_circuit_transition(self, from_state: str, to_state: str):
        """Record circuit breaker state transition."""
        self.circuit_state_transitions += 1
        logger.info(f"Circuit transition: {from_state} -> {to_state}")
        
    def record_circuit_failure(self):
        """Record circuit breaker failure."""
        self.circuit_failures += 1
        
    def record_circuit_recovery(self):
        """Record successful circuit recovery."""
        self.circuit_recoveries += 1
        
    def record_circuit_rejection(self):
        """Record request rejected by open circuit."""
        self.circuit_rejections += 1
        
    def record_cache_hit(self):
        """Record cache hit."""
        self.cache_hits += 1
        self.cache_hit_rate_window.append(1)
        
    def record_cache_miss(self):
        """Record cache miss."""
        self.cache_misses += 1
        self.cache_hit_rate_window.append(0)
        
    def record_cache_eviction(self):
        """Record cache eviction."""
        self.cache_evictions += 1
        
    def record_latency(self, latency_ms: float):
        """Record request latency in milliseconds."""
        self.request_latencies.append(latency_ms)
        
    def record_error(self):
        """Record error occurrence."""
        self.error_count += 1
        
    def record_request(self):
        """Record total request."""
        self.request_count += 1
        
    def get_hit_rate(self) -> float:
        """Calculate current cache hit rate."""
        if not self.cache_hit_rate_window:
            return 0.0
        return sum(self.cache_hit_rate_window) / len(self.cache_hit_rate_window)
    
    def get_latency_percentiles(self) -> Dict[str, float]:
        """Calculate latency percentiles (p50, p95, p99)."""
        if not self.request_latencies:
            return {"p50": 0.0, "p95": 0.0, "p99": 0.0}
        
        sorted_latencies = sorted(self.request_latencies)
        n = len(sorted_latencies)
        
        return {
            "p50": sorted_latencies[int(n * 0.50)],
            "p95": sorted_latencies[int(n * 0.95)],
            "p99": sorted_latencies[int(n * 0.99)] if n >= 100 else sorted_latencies[-1],
        }
    
    def get_error_rate(self) -> float:
        """Calculate current error rate."""
        if self.request_count == 0:
            return 0.0
        return self.error_count / self.request_count
    
    def get_avg_latency(self) -> float:
        """Calculate average latency."""
        if not self.request_latencies:
            return 0.0
        return sum(self.request_latencies) / len(self.request_latencies)
    
    def snapshot(self) -> MetricsSnapshot:
        """Create metrics snapshot for export."""
        snapshot = MetricsSnapshot(
            timestamp=time.time(),
            circuit_breaker={
                "state_transitions": self.circuit_state_transitions,
                "failures": self.circuit_failures,
                "recoveries": self.circuit_recoveries,
                "rejections": self.circuit_rejections,
            },
            cache={
                "hits": self.cache_hits,
                "misses": self.cache_misses,
                "evictions": self.cache_evictions,
                "hit_rate": self.get_hit_rate(),
            },
            system={
                "request_count": self.request_count,
                "error_count": self.error_count,
                "error_rate": self.get_error_rate(),
                "avg_latency": self.get_avg_latency(),
                "latency_percentiles": self.get_latency_percentiles(),
            }
        )
        self._snapshots.append(snapshot)
        return snapshot
    
    def export_prometheus_format(self) -> str:
        """Export metrics in Prometheus exposition format."""
        snapshot = self.snapshot()
        lines = []
        
        # Circuit breaker metrics
        lines.append("# HELP circuit_state_transitions Total circuit state transitions")
        lines.append("# TYPE circuit_state_transitions counter")
        lines.append(f"circuit_state_transitions {snapshot.circuit_breaker['state_transitions']}")
        
        lines.append("# HELP circuit_failures Total circuit failures")
        lines.append("# TYPE circuit_failures counter")
        lines.append(f"circuit_failures {snapshot.circuit_breaker['failures']}")
        
        lines.append("# HELP circuit_recoveries Total circuit recoveries")
        lines.append("# TYPE circuit_recoveries counter")
        lines.append(f"circuit_recoveries {snapshot.circuit_breaker['recoveries']}")
        
        lines.append("# HELP circuit_rejections Total requests rejected by open circuit")
        lines.append("# TYPE circuit_rejections counter")
        lines.append(f"circuit_rejections {snapshot.circuit_breaker['rejections']}")
        
        # Cache metrics
        lines.append("# HELP cache_hits Total cache hits")
        lines.append("# TYPE cache_hits counter")
        lines.append(f"cache_hits {snapshot.cache['hits']}")
        
        lines.append("# HELP cache_misses Total cache misses")
        lines.append("# TYPE cache_misses counter")
        lines.append(f"cache_misses {snapshot.cache['misses']}")
        
        lines.append("# HELP cache_hit_rate Current cache hit rate")
        lines.append("# TYPE cache_hit_rate gauge")
        lines.append(f"cache_hit_rate {snapshot.cache['hit_rate']:.4f}")
        
        lines.append("# HELP cache_evictions Total cache evictions")
        lines.append("# TYPE cache_evictions counter")
        lines.append(f"cache_evictions {snapshot.cache['evictions']}")
        
        # System metrics
        lines.append("# HELP request_count Total requests")
        lines.append("# TYPE request_count counter")
        lines.append(f"request_count {snapshot.system['request_count']}")
        
        lines.append("# HELP error_count Total errors")
        lines.append("# TYPE error_count counter")
        lines.append(f"error_count {snapshot.system['error_count']}")
        
        lines.append("# HELP error_rate Current error rate")
        lines.append("# TYPE error_rate gauge")
        lines.append(f"error_rate {snapshot.system['error_rate']:.4f}")
        
        latencies = snapshot.system['latency_percentiles']
        lines.append("# HELP latency_p50 50th percentile latency in ms")
        lines.append("# TYPE latency_p50 gauge")
        lines.append(f"latency_p50 {latencies['p50']:.2f}")
        
        lines.append("# HELP latency_p95 95th percentile latency in ms")
        lines.append("# TYPE latency_p95 gauge")
        lines.append(f"latency_p95 {latencies['p95']:.2f}")
        
        lines.append("# HELP latency_p99 99th percentile latency in ms")
        lines.append("# TYPE latency_p99 gauge")
        lines.append(f"latency_p99 {latencies['p99']:.2f}")
        
        return "\n".join(lines)


# Global metrics collector instance
metrics = MetricsCollector()


@contextmanager
def measure_latency(operation: str):
    """Context manager to measure operation latency."""
    start = time.time()
    try:
        yield
    except Exception:
        metrics.record_error()
        raise
    finally:
        latency_ms = (time.time() - start) * 1000
        metrics.record_latency(latency_ms)
        metrics.record_request()
        logger.debug(f"{operation} latency: {latency_ms:.2f}ms")

"""Tests for observability and metrics collection.

Phase 5: Production Readiness - Observability Tests
"""

import pytest
import time
from monitoring.metrics import MetricsCollector, measure_latency, metrics


class TestMetricsCollector:
    """Tests for metrics collection system."""

    def test_circuit_breaker_metrics(self):
        """[OBS01] Circuit breaker metrics tracked correctly."""
        collector = MetricsCollector()
        
        # Record some metrics
        collector.record_circuit_transition("closed", "open")
        collector.record_circuit_transition("open", "half_open")
        collector.record_circuit_transition("half_open", "closed")
        
        collector.record_circuit_failure()
        collector.record_circuit_failure()
        collector.record_circuit_recovery()
        
        collector.record_circuit_rejection()
        collector.record_circuit_rejection()
        
        # Verify counts
        assert collector.circuit_state_transitions == 3
        assert collector.circuit_failures == 2
        assert collector.circuit_recoveries == 1
        assert collector.circuit_rejections == 2

    def test_cache_metrics(self):
        """[OBS02] Cache hit/miss metrics tracked correctly."""
        collector = MetricsCollector()
        
        # Simulate 10 lookups: 7 hits, 3 misses
        for i in range(10):
            if i < 7:
                collector.record_cache_hit()
            else:
                collector.record_cache_miss()
        
        # Record evictions
        collector.record_cache_eviction()
        collector.record_cache_eviction()
        
        # Verify counts
        assert collector.cache_hits == 7
        assert collector.cache_misses == 3
        assert collector.get_hit_rate() == 0.7
        assert collector.cache_evictions == 2

    def test_latency_percentiles(self):
        """[OBS03] Latency percentiles calculated correctly."""
        collector = MetricsCollector()
        
        # Record latencies: 0ms to 99ms
        for i in range(100):
            collector.record_latency(float(i))
        
        percentiles = collector.get_latency_percentiles()
        
        # Verify percentiles (relaxed for integer indexing)
        assert 49 <= percentiles["p50"] <= 51
        assert 94 <= percentiles["p95"] <= 96
        assert 98 <= percentiles["p99"] <= 100

    def test_error_rate_calculation(self):
        """[OBS04] Error rate calculated correctly."""
        collector = MetricsCollector()
        
        # 100 requests, 5 errors
        for _ in range(100):
            collector.record_request()
        for _ in range(5):
            collector.record_error()
        
        assert collector.get_error_rate() == 0.05  # 5%

    def test_snapshot_creation(self):
        """[OBS05] Metrics snapshot contains all data."""
        collector = MetricsCollector()
        
        collector.record_circuit_failure()
        collector.record_cache_hit()
        collector.record_latency(10.0)
        collector.record_request()
        
        snapshot = collector.snapshot()
        
        assert snapshot.timestamp > 0
        assert snapshot.circuit_breaker["failures"] == 1
        assert snapshot.cache["hits"] == 1
        assert snapshot.system["request_count"] == 1
        assert "p50" in snapshot.system["latency_percentiles"]

    def test_prometheus_export_format(self):
        """[OBS06] Prometheus format export works."""
        collector = MetricsCollector()
        
        collector.record_circuit_failure()
        collector.record_cache_hit()
        collector.record_request()
        
        output = collector.export_prometheus_format()
        
        # Verify Prometheus format
        assert "circuit_failures" in output
        assert "cache_hits" in output
        assert "request_count" in output
        assert "# HELP" in output
        assert "# TYPE" in output


class TestMeasureLatency:
    """Tests for latency measurement context manager."""

    def test_latency_measurement_success(self):
        """[OBS07] Latency measured for successful operation."""
        # Use global metrics instance since measure_latency uses it
        from monitoring.metrics import metrics
        
        initial_count = len(metrics.request_latencies)
        
        with measure_latency("test_op"):
            time.sleep(0.001)  # 1ms
        
        # Should have recorded latency and request
        assert len(metrics.request_latencies) == initial_count + 1
        assert metrics.request_count >= 1

    def test_latency_measurement_error(self):
        """[OBS08] Error recorded on exception."""
        # Use global metrics instance
        from monitoring.metrics import metrics
        
        initial_errors = metrics.error_count
        
        try:
            with measure_latency("test_op"):
                raise ValueError("test error")
        except ValueError:
            pass
        
        # Should have recorded error
        assert metrics.error_count == initial_errors + 1


class TestGlobalMetrics:
    """Tests for global metrics instance."""

    def test_global_metrics_singleton(self):
        """[OBS09] Global metrics instance accessible."""
        from monitoring.metrics import metrics
        
        # Should be able to record and retrieve
        metrics.record_circuit_failure()
        metrics.record_cache_hit()
        
        snapshot = metrics.snapshot()
        assert snapshot.circuit_breaker["failures"] >= 1
        assert snapshot.cache["hits"] >= 1

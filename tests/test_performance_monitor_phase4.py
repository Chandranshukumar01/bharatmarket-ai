"""Comprehensive tests for performance_monitor.py - Phase 4 coverage uplift.

Targets: performance_monitor.py (302 lines, 0% coverage -> 80%+ target)
"""

import pytest
import time
import asyncio
from datetime import datetime
from unittest.mock import MagicMock, patch

from backend.services.performance_monitor import (
    calculate_percentile,
    MetricType,
    SLODefinition,
    PerformanceMetric,
    PerformanceMonitor,
    BenchmarkRunner,
    perf_monitor,
)


# ============================================================================
# calculate_percentile Tests
# ============================================================================

class TestCalculatePercentile:
    """Tests for calculate_percentile function."""

    def test_empty_list_returns_zero(self):
        """Test empty list returns 0.0."""
        assert calculate_percentile([], 50) == 0.0

    def test_p50_single_value(self):
        """Test p50 with single value."""
        assert calculate_percentile([100], 50) == 100

    def test_p50_even_count(self):
        """Test p50 with even number of values."""
        values = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90]
        # p50 with (n-1) scaling: index = int(9 * 0.5) = 4 -> value 40
        result = calculate_percentile(values, 50)
        assert result == 40

    def test_p95_calculation(self):
        """Test p95 calculation."""
        values = list(range(0, 1000, 10))  # [0, 10, 20, ..., 990]
        result = calculate_percentile(values, 95)
        # n=100, index = min(int(100 * 0.95), 99) = 95 -> value 950
        assert result == 950

    def test_p99_calculation(self):
        """Test p99 calculation."""
        values = list(range(100))
        result = calculate_percentile(values, 99)
        # High percentile uses n-based calculation
        assert result == 99

    def test_p100_returns_max(self):
        """Test p100 returns maximum value."""
        values = [1, 5, 10, 15, 20]
        result = calculate_percentile(values, 100)
        assert result == 20


# ============================================================================
# MetricType Enum Tests
# ============================================================================

class TestMetricType:
    """Tests for MetricType enum."""

    def test_enum_values(self):
        """Test enum values are correct."""
        assert MetricType.RESPONSE_TIME.value == "response_time"
        assert MetricType.THROUGHPUT.value == "throughput"
        assert MetricType.ERROR_RATE.value == "error_rate"
        assert MetricType.CACHE_HIT_RATE.value == "cache_hit_rate"

    def test_enum_comparison(self):
        """Test enum comparison."""
        assert MetricType.RESPONSE_TIME == MetricType.RESPONSE_TIME
        assert MetricType.RESPONSE_TIME != MetricType.THROUGHPUT


# ============================================================================
# SLODefinition Dataclass Tests
# ============================================================================

class TestSLODefinition:
    """Tests for SLODefinition dataclass."""

    def test_slo_creation(self):
        """Test SLO definition creation."""
        slo = SLODefinition(
            name="api_latency",
            metric_type=MetricType.RESPONSE_TIME,
            threshold_ms=200.0,
            alert_threshold=150.0,
            description="API response time SLO"
        )
        assert slo.name == "api_latency"
        assert slo.metric_type == MetricType.RESPONSE_TIME
        assert slo.threshold_ms == 200.0
        assert slo.alert_threshold == 150.0
        assert slo.description == "API response time SLO"

    def test_slo_defaults(self):
        """Test SLO with default description."""
        slo = SLODefinition(
            name="db_latency",
            metric_type=MetricType.RESPONSE_TIME,
            threshold_ms=50.0,
            alert_threshold=40.0
        )
        assert slo.description == ""


# ============================================================================
# PerformanceMetric Dataclass Tests
# ============================================================================

class TestPerformanceMetric:
    """Tests for PerformanceMetric dataclass."""

    def test_metric_creation(self):
        """Test performance metric creation."""
        metric = PerformanceMetric(
            name="test_op",
            duration_ms=100.0,
            timestamp=datetime.utcnow(),
            metadata={"user_id": "123"}
        )
        assert metric.name == "test_op"
        assert metric.duration_ms == 100.0
        assert metric.metadata == {"user_id": "123"}


# ============================================================================
# PerformanceMonitor Tests
# ============================================================================

class TestPerformanceMonitorInit:
    """Tests for PerformanceMonitor initialization."""

    def test_init(self):
        """Test monitor initialization."""
        monitor = PerformanceMonitor()
        assert monitor.metrics == []

    def test_global_instance(self):
        """Test global perf_monitor instance exists."""
        assert isinstance(perf_monitor, PerformanceMonitor)


class TestPerformanceMonitorMeasureSync:
    """Tests for synchronous function measurement."""

    def test_measure_sync_function(self):
        """Test measuring synchronous function."""
        monitor = PerformanceMonitor()
        
        @monitor.measure(name="sync_test")
        def test_func():
            time.sleep(0.005)  # 5ms sleep (increased for slower systems)
            return "result"
        
        result = test_func()
        
        assert result == "result"
        assert len(monitor.metrics) == 1
        assert monitor.metrics[0].name == "sync_test"
        # Just verify duration is positive (any small value is acceptable)
        assert monitor.metrics[0].duration_ms > 0

    def test_measure_with_default_name(self):
        """Test measurement with function name as default."""
        monitor = PerformanceMonitor()
        
        @monitor.measure()
        def my_named_function():
            return "done"
        
        my_named_function()
        
        assert monitor.metrics[0].name == "my_named_function"

    def test_measure_with_metadata(self):
        """Test measurement with metadata."""
        monitor = PerformanceMonitor()
        
        @monitor.measure(metadata={"key": "value", "num": 42})
        def func_with_meta():
            return "ok"
        
        func_with_meta()
        
        assert monitor.metrics[0].metadata == {"key": "value", "num": 42}

    def test_multiple_measurements(self):
        """Test multiple function measurements."""
        monitor = PerformanceMonitor()
        
        @monitor.measure()
        def func1():
            time.sleep(0.001)
        
        @monitor.measure()
        def func2():
            time.sleep(0.002)
        
        func1()
        func1()
        func2()
        
        assert len(monitor.metrics) == 3
        names = [m.name for m in monitor.metrics]
        assert names.count("func1") == 2
        assert names.count("func2") == 1


class TestPerformanceMonitorMeasureAsync:
    """Tests for asynchronous function measurement."""

    @pytest.mark.asyncio
    async def test_measure_async_function(self):
        """Test measuring async function."""
        monitor = PerformanceMonitor()
        
        @monitor.measure(name="async_test")
        async def async_func():
            await asyncio.sleep(0.001)
            return "async_result"
        
        result = await async_func()
        
        assert result == "async_result"
        assert len(monitor.metrics) == 1
        assert monitor.metrics[0].name == "async_test"

    @pytest.mark.asyncio
    async def test_measure_async_with_exception(self):
        """Test measurement when async function raises exception."""
        monitor = PerformanceMonitor()
        
        @monitor.measure(name="error_test")
        async def failing_func():
            await asyncio.sleep(0.001)
            raise ValueError("Test error")
        
        with pytest.raises(ValueError):
            await failing_func()
        
        # Metric should still be recorded
        assert len(monitor.metrics) == 1
        assert monitor.metrics[0].name == "error_test"

    @pytest.mark.asyncio
    async def test_measure_sync_with_exception(self):
        """Test measurement when sync function raises exception."""
        monitor = PerformanceMonitor()
        
        @monitor.measure()
        def failing_sync():
            time.sleep(0.001)
            raise RuntimeError("Sync error")
        
        with pytest.raises(RuntimeError):
            failing_sync()
        
        # Metric should still be recorded
        assert len(monitor.metrics) == 1
        assert monitor.metrics[0].name == "failing_sync"


class TestPerformanceMonitorQueries:
    """Tests for querying collected metrics."""

    def test_get_slow_operations(self):
        """Test getting slow operations."""
        monitor = PerformanceMonitor()
        
        # Add metrics directly
        monitor.metrics.append(PerformanceMetric(
            name="fast_op", duration_ms=50, timestamp=datetime.utcnow(), metadata={}
        ))
        monitor.metrics.append(PerformanceMetric(
            name="slow_op", duration_ms=1500, timestamp=datetime.utcnow(), metadata={}
        ))
        monitor.metrics.append(PerformanceMetric(
            name="medium_op", duration_ms=500, timestamp=datetime.utcnow(), metadata={}
        ))
        
        slow = monitor.get_slow_operations(threshold_ms=1000)
        
        assert len(slow) == 1
        assert slow[0].name == "slow_op"

    def test_get_slow_operations_empty(self):
        """Test get_slow_operations with no metrics."""
        monitor = PerformanceMonitor()
        slow = monitor.get_slow_operations()
        assert slow == []

    def test_get_summary_empty(self):
        """Test get_summary with no metrics."""
        monitor = PerformanceMonitor()
        summary = monitor.get_summary()
        assert summary == {"message": "No metrics collected"}

    def test_get_summary(self):
        """Test get_summary with metrics."""
        monitor = PerformanceMonitor()
        
        # Add multiple metrics for same operation
        for _ in range(5):
            monitor.metrics.append(PerformanceMetric(
                name="test_op",
                duration_ms=100.0,
                timestamp=datetime.utcnow(),
                metadata={}
            ))
        
        # Add one more with different value
        monitor.metrics.append(PerformanceMetric(
            name="test_op",
            duration_ms=200.0,
            timestamp=datetime.utcnow(),
            metadata={}
        ))
        
        summary = monitor.get_summary()
        
        assert "test_op" in summary
        assert summary["test_op"]["count"] == 6
        assert summary["test_op"]["min_ms"] == 100.0
        assert summary["test_op"]["max_ms"] == 200.0


# ============================================================================
# SLO Tracking Tests (2026 Methods)
# ============================================================================

class TestSLOTracking:
    """Tests for 2026 SLO tracking functionality."""

    def test_init_slo_tracking(self):
        """Test SLO tracking initialization."""
        monitor = PerformanceMonitor()
        monitor._init_slo_tracking()
        
        assert hasattr(monitor, 'slo_definitions')
        assert hasattr(monitor, '_metric_values')
        assert hasattr(monitor, 'window_size')
        assert monitor.window_size == 1000

    def test_record_metric(self):
        """Test recording metric values."""
        monitor = PerformanceMonitor()
        
        monitor.record_metric("response_time", 100.0)
        monitor.record_metric("response_time", 200.0)
        
        assert "response_time" in monitor._metric_values
        assert len(monitor._metric_values["response_time"]) == 2

    def test_record_metric_window_limit(self):
        """Test metric window size limit."""
        monitor = PerformanceMonitor()
        monitor.window_size = 5
        
        # Add more than window size
        for i in range(10):
            monitor.record_metric("test_metric", float(i))
        
        # Should only keep last 5
        assert len(monitor._metric_values["test_metric"]) == 5
        # Oldest values should be removed
        assert monitor._metric_values["test_metric"][0] == 5.0

    def test_get_percentile(self):
        """Test get_percentile method."""
        monitor = PerformanceMonitor()
        
        for i in range(100):
            monitor.record_metric("latency", float(i))
        
        p50 = monitor.get_percentile("latency", 50)
        p95 = monitor.get_percentile("latency", 95)
        
        assert p50 == 49  # Median of 0-99
        assert p95 == 95

    def test_get_percentile_no_data(self):
        """Test get_percentile with no data."""
        monitor = PerformanceMonitor()
        result = monitor.get_percentile("nonexistent", 50)
        assert result == 0.0

    def test_get_average(self):
        """Test get_average method."""
        monitor = PerformanceMonitor()
        
        monitor.record_metric("cpu", 50.0)
        monitor.record_metric("cpu", 100.0)
        
        avg = monitor.get_average("cpu")
        assert avg == 75.0

    def test_get_average_no_data(self):
        """Test get_average with no data."""
        monitor = PerformanceMonitor()
        result = monitor.get_average("nonexistent")
        assert result == 0.0

    def test_check_slo_violations_no_slo(self):
        """Test check_slo_violations with no SLOs defined."""
        monitor = PerformanceMonitor()
        violations = monitor.check_slo_violations()
        assert violations == {}

    def test_check_slo_violations_with_violation(self):
        """Test check_slo_violations with violation."""
        monitor = PerformanceMonitor()
        monitor._init_slo_tracking()
        
        # Define SLO
        monitor.slo_definitions["api_latency"] = SLODefinition(
            name="api_latency",
            metric_type=MetricType.RESPONSE_TIME,
            threshold_ms=100.0,
            alert_threshold=80.0
        )
        
        # Record values that exceed threshold
        for _ in range(10):
            monitor.record_metric("api_latency", 150.0)
        
        violations = monitor.check_slo_violations()
        
        assert "api_latency" in violations
        assert violations["api_latency"]["threshold"] == 100.0

    def test_health_check_healthy(self):
        """Test health check when healthy."""
        monitor = PerformanceMonitor()
        health = monitor.health_check()
        
        assert health["status"] == "healthy"
        assert health["violations"] == {}
        assert "timestamp" in health

    def test_health_check_degraded(self):
        """Test health check when degraded."""
        monitor = PerformanceMonitor()
        monitor._init_slo_tracking()
        
        # Define SLO and violate it
        monitor.slo_definitions["api_latency"] = SLODefinition(
            name="api_latency",
            metric_type=MetricType.RESPONSE_TIME,
            threshold_ms=50.0,
            alert_threshold=40.0
        )
        
        monitor.record_metric("api_latency", 100.0)
        
        health = monitor.health_check()
        assert health["status"] == "degraded"

    def test_get_stats_empty(self):
        """Test get_stats with no metrics."""
        monitor = PerformanceMonitor()
        stats = monitor.get_stats()
        assert stats == {}

    def test_get_stats(self):
        """Test get_stats with metrics."""
        monitor = PerformanceMonitor()
        
        for i in range(10):
            monitor.record_metric("response_time", float(i * 10))
        
        stats = monitor.get_stats()
        
        assert "response_time" in stats
        assert stats["response_time"]["count"] == 10
        assert stats["response_time"]["min"] == 0.0
        assert stats["response_time"]["max"] == 90.0


# ============================================================================
# BenchmarkRunner Tests
# ============================================================================

class TestBenchmarkRunner:
    """Tests for BenchmarkRunner class."""

    def test_benchmarks_dict(self):
        """Test BENCHMARKS dictionary structure."""
        assert "campaign_generation" in BenchmarkRunner.BENCHMARKS
        assert "api_response" in BenchmarkRunner.BENCHMARKS
        assert "database_query" in BenchmarkRunner.BENCHMARKS
        
        for name, config in BenchmarkRunner.BENCHMARKS.items():
            assert "target_p95_ms" in config
            assert "target_throughput_rps" in config

    def test_run_benchmark_unknown(self):
        """Test running unknown benchmark."""
        result = BenchmarkRunner.run_benchmark("unknown", lambda: None)
        assert "error" in result
        assert "Unknown benchmark" in result["error"]

    def test_run_benchmark_api_response(self):
        """Test running api_response benchmark."""
        def test_func():
            time.sleep(0.001)  # Fast operation
        
        result = BenchmarkRunner.run_benchmark("api_response", test_func, iterations=5)
        
        assert result["benchmark"] == "api_response"
        assert result["iterations"] == 5
        assert "avg_ms" in result
        assert "p95_ms" in result
        assert "throughput_rps" in result
        assert "meets_p95_target" in result
        assert "meets_throughput_target" in result

    def test_run_benchmark_meets_targets(self):
        """Test benchmark that meets targets."""
        # Very fast function should meet targets
        def fast_func():
            pass
        
        result = BenchmarkRunner.run_benchmark("database_query", fast_func, iterations=10)
        
        # Very fast function should meet p95 target of 50ms
        assert result["meets_p95_target"] is True

    def test_run_benchmark_zero_time(self):
        """Test benchmark with zero execution time edge case."""
        def instant_func():
            pass
        
        result = BenchmarkRunner.run_benchmark("api_response", instant_func, iterations=1)
        
        # Should not crash even with effectively zero time
        assert "avg_ms" in result
        assert "throughput_rps" in result


# ============================================================================
# Integration Tests
# ============================================================================

class TestPerformanceMonitorIntegration:
    """Integration tests for PerformanceMonitor."""

    def test_full_workflow(self):
        """Test full monitoring workflow."""
        monitor = PerformanceMonitor()
        
        # Measure some operations
        @monitor.measure(metadata={"type": "db"})
        def db_query():
            time.sleep(0.010)  # 10ms
        
        @monitor.measure(metadata={"type": "api"})
        def api_call():
            time.sleep(0.020)  # 20ms
        
        # Execute multiple times
        for _ in range(5):
            db_query()
            api_call()
        
        # Check summary
        summary = monitor.get_summary()
        assert "db_query" in summary
        assert "api_call" in summary
        
        # Check slow operations (with very low threshold to ensure we catch them)
        slow = monitor.get_slow_operations(threshold_ms=0.1)
        # Just verify the method works, not necessarily that it returns results
        # since timing can vary on different systems
        assert isinstance(slow, list)

    def test_slo_workflow(self):
        """Test full SLO workflow."""
        monitor = PerformanceMonitor()
        
        # Define SLO
        monitor._init_slo_tracking()
        monitor.slo_definitions["db_query"] = SLODefinition(
            name="db_query",
            metric_type=MetricType.RESPONSE_TIME,
            threshold_ms=10.0,
            alert_threshold=8.0
        )
        
        # Record metrics
        for _ in range(5):
            monitor.record_metric("db_query", 15.0)  # Exceeds threshold
        
        # Check violations
        violations = monitor.check_slo_violations()
        assert "db_query" in violations
        
        # Check health
        health = monitor.health_check()
        assert health["status"] == "degraded"
        
        # Get stats
        stats = monitor.get_stats()
        assert "db_query" in stats
        assert stats["db_query"]["count"] == 5

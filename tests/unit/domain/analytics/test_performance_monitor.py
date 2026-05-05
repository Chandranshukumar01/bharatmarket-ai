"""Risk-based comprehensive tests for Performance Monitor - Week 2 Priority.

Risk Score: 2.16 (Revenue/Observability - Silent degradation detection)
Focus: Anomaly detection, percentile correctness, SLO monitoring
"""

import pytest
import asyncio
import time
from datetime import datetime, UTC
from unittest.mock import patch, MagicMock
from hypothesis import given, settings, assume
import hypothesis.strategies as st
from apps.backend.domain.analytics.performance_monitor import (
    calculate_percentile,
    MetricType,
    SLODefinition,
    PerformanceMetric,
    PerformanceMonitor,
)


# ============================================================================
# A. PERCENTILE CALCULATION CORRECTNESS (CRITICAL)
# ============================================================================

class TestPercentileCorrectness:
    """CRITICAL: Percentile math must be correct for SLO compliance.
    
    Risk: Wrong p95 = missed SLA violations = revenue loss
    """

    PERCENTILE_TEST_CASES = [
        # (values, percentile, expected)
        ([0, 10, 20, 30, 40, 50, 60, 70, 80, 90], 50, 40),  # p50
        ([0, 10, 20, 30, 40, 50, 60, 70, 80, 90], 95, 90),  # p95
        ([0, 10, 20, 30, 40], 50, 20),  # p50 with 5 values
        ([0, 10, 20, 30, 40], 95, 40),  # p95 with 5 values
        (list(range(0, 1000, 10)), 95, 950),  # p95 with 100 values
        ([5], 50, 5),  # single value
        ([], 50, 0.0),  # empty list
    ]

    @pytest.mark.parametrize("values,percentile,expected", PERCENTILE_TEST_CASES)
    def test_percentile_calculation(self, values, percentile, expected):
        """
        BEHAVIOR_ID: PERF_001
        BEHAVIOR: Percentile calculation must match statistical definition.
        """
        result = calculate_percentile(values, percentile)
        assert result == expected, f"p{percentile} of {values} should be {expected}, got {result}"

    @given(st.lists(st.floats(min_value=0, max_value=1000), min_size=1, max_size=50), st.integers(min_value=0, max_value=100))
    @settings(max_examples=50)
    def test_percentile_bounds(self, values, percentile):
        """
        BEHAVIOR_ID: PERF_002
        BEHAVIOR: Percentile must be within bounds of data.
        """
        assume(len(values) > 0)
        
        result = calculate_percentile(values, percentile)
        
        assert min(values) <= result <= max(values), f"p{percentile} out of bounds"

    @given(st.lists(st.floats(min_value=0, max_value=1000), min_size=2, max_size=50))
    @settings(max_examples=30)
    def test_p50_less_than_p95(self, values):
        """
        BEHAVIOR_ID: PERF_003
        BEHAVIOR: p50 must be <= p95.
        """
        p50 = calculate_percentile(values, 50)
        p95 = calculate_percentile(values, 95)
        
        assert p50 <= p95, f"p50 ({p50}) > p95 ({p95})"


# ============================================================================
# B. PERFORMANCE MONITORING ACCURACY
# ============================================================================

class TestPerformanceMonitoring:
    """CRITICAL: Timing measurements must be accurate for SLOs."""

    def test_decorator_captures_sync_function(self):
        """
        BEHAVIOR_ID: PERF_004
        BEHAVIOR: Sync function timing must be captured.
        """
        monitor = PerformanceMonitor()

        @monitor.measure(name="test_sync")
        def slow_function():
            time.sleep(0.01)  # 10ms
            return "done"

        result = slow_function()
        
        assert result == "done"
        assert len(monitor.metrics) == 1
        assert monitor.metrics[0].name == "test_sync"
        assert monitor.metrics[0].duration_ms >= 10  # At least 10ms

    @pytest.mark.asyncio
    async def test_decorator_captures_async_function(self):
        """
        BEHAVIOR_ID: PERF_005
        BEHAVIOR: Async function timing must be captured.
        """
        monitor = PerformanceMonitor()

        @monitor.measure(name="test_async")
        async def async_slow():
            await asyncio.sleep(0.05)
            return "async_done"

        result = await async_slow()
        
        assert result == "async_done"
        assert len(monitor.metrics) == 1
        assert monitor.metrics[0].name == "test_async"
        assert monitor.metrics[0].duration_ms >= 5  # Relaxed for Windows timer resolution

    def test_decorator_preserves_function_metadata(self):
        """
        BEHAVIOR_ID: PERF_006
        BEHAVIOR: Decorator must preserve __name__ and docstring.
        """
        monitor = PerformanceMonitor()

        @monitor.measure()
        def documented_function():
            """This is a docstring."""
            return 42

        assert documented_function.__name__ == "documented_function"
        assert documented_function.__doc__ == "This is a docstring."


# ============================================================================
# C. SLO COMPLIANCE MONITORING
# ============================================================================

class TestSLOCompliance:
    """HIGH: SLO definitions and compliance tracking."""

    def test_slo_definition_creation(self):
        """
        BEHAVIOR_ID: PERF_007
        BEHAVIOR: SLO definitions must be creatable with all fields.
        """
        slo = SLODefinition(
            name="response_time_p95",
            metric=MetricType.RESPONSE_TIME,
            threshold_ms=200,
            alert_threshold=0.95,
            description="95th percentile response time"
        )

        assert slo.name == "response_time_p95"
        assert slo.metric == MetricType.RESPONSE_TIME
        assert slo.threshold_ms == 200
        assert slo.alert_threshold == 0.95

    def test_metric_type_enum_values(self):
        """
        BEHAVIOR_ID: PERF_008
        BEHAVIOR: All metric types must be defined.
        """
        assert MetricType.RESPONSE_TIME.value == "response_time"
        assert MetricType.THROUGHPUT.value == "throughput"
        assert MetricType.ERROR_RATE.value == "error_rate"
        assert MetricType.CACHE_HIT_RATE.value == "cache_hit_rate"


# ============================================================================
# D. SLOW OPERATION DETECTION
# ============================================================================

class TestSlowOperationDetection:
    """HIGH: Must identify operations exceeding thresholds."""

    def test_detects_slow_operations(self):
        """
        BEHAVIOR_ID: PERF_009
        BEHAVIOR: Operations > threshold must be flagged.
        """
        monitor = PerformanceMonitor()

        # Add some metrics
        monitor.metrics = [
            PerformanceMetric("fast_op", 50, datetime.now(UTC), {}),
            PerformanceMetric("slow_op", 1500, datetime.now(UTC), {}),
            PerformanceMetric("another_fast", 100, datetime.now(UTC), {}),
            PerformanceMetric("very_slow", 5000, datetime.now(UTC), {}),
        ]

        slow_ops = monitor.get_slow_operations(threshold_ms=1000)

        assert len(slow_ops) == 2
        assert all(op.duration_ms > 1000 for op in slow_ops)

    def test_empty_metrics_returns_empty(self):
        """
        BEHAVIOR_ID: PERF_010
        BEHAVIOR: Empty metrics should return empty slow list.
        """
        monitor = PerformanceMonitor()

        slow_ops = monitor.get_slow_operations(threshold_ms=1000)

        assert slow_ops == []


# ============================================================================
# E. SUMMARY STATISTICS
# ============================================================================

class TestSummaryStatistics:
    """HIGH: Summary must provide accurate statistics."""

    def test_summary_with_multiple_operations(self):
        """
        BEHAVIOR_ID: PERF_011
        BEHAVIOR: Summary must aggregate by operation name.
        """
        monitor = PerformanceMonitor()

        # Add multiple operations of same type
        for i in range(10):
            monitor.metrics.append(
                PerformanceMetric("api_call", 100 + i * 10, datetime.now(UTC), {})
            )

        summary = monitor.get_summary()

        assert "api_call" in summary
        assert summary["api_call"]["count"] == 10
        assert summary["api_call"]["min_ms"] == 100
        assert summary["api_call"]["max_ms"] == 190
        assert summary["api_call"]["p95_ms"] > 0

    def test_summary_empty_metrics(self):
        """
        BEHAVIOR_ID: PERF_012
        BEHAVIOR: Empty metrics should return message.
        """
        monitor = PerformanceMonitor()

        summary = monitor.get_summary()

        assert "message" in summary
        assert summary["message"] == "No metrics collected"

    def test_summary_multiple_operation_types(self):
        """
        BEHAVIOR_ID: PERF_013
        BEHAVIOR: Summary must handle different operation types.
        """
        monitor = PerformanceMonitor()

        monitor.metrics = [
            PerformanceMetric("read", 50, datetime.now(UTC), {}),
            PerformanceMetric("write", 100, datetime.now(UTC), {}),
            PerformanceMetric("read", 60, datetime.now(UTC), {}),
            PerformanceMetric("delete", 200, datetime.now(UTC), {}),
        ]

        summary = monitor.get_summary()

        assert "read" in summary
        assert "write" in summary
        assert "delete" in summary
        assert summary["read"]["count"] == 2


# ============================================================================
# F. PROPERTY-BASED TESTS
# ============================================================================

class TestPerformanceProperties:
    """Property-based tests using Hypothesis."""

    @given(st.lists(st.floats(min_value=0, max_value=10000), min_size=1, max_size=100))
    @settings(max_examples=50)
    def test_percentile_monotonic(self, values):
        """
        BEHAVIOR_ID: PERF_014
        BEHAVIOR: Higher percentiles must give >= values.
        """
        p25 = calculate_percentile(values, 25)
        p50 = calculate_percentile(values, 50)
        p75 = calculate_percentile(values, 75)
        p95 = calculate_percentile(values, 95)

        assert p25 <= p50 <= p75 <= p95

    def test_summary_statistics_consistency(self):
        """
        BEHAVIOR_ID: PERF_015
        BEHAVIOR: Summary stats must be internally consistent.
        """
        monitor = PerformanceMonitor()

        # Add random-like data
        for i in range(20):
            monitor.metrics.append(
                PerformanceMetric("test_op", float(i * 10), datetime.now(UTC), {})
            )

        summary = monitor.get_summary()["test_op"]

        # min <= avg <= max
        assert summary["min_ms"] <= summary["avg_ms"] <= summary["max_ms"]
        # p95 <= max
        assert summary["p95_ms"] <= summary["max_ms"]
        # min <= p95
        assert summary["min_ms"] <= summary["p95_ms"]


# ============================================================================
# G. EDGE CASES AND ROBUSTNESS
# ============================================================================

class TestEdgeCases:
    """HIGH: Monitor must handle edge cases gracefully."""

    def test_very_fast_operation(self):
        """
        BEHAVIOR_ID: PERF_016
        BEHAVIOR: Very fast operations should have near-zero duration.
        """
        monitor = PerformanceMonitor()

        @monitor.measure()
        def instant():
            return 1

        instant()

        assert len(monitor.metrics) == 1
        assert monitor.metrics[0].duration_ms >= 0

    @pytest.mark.asyncio
    async def test_exception_still_records_metric(self):
        """
        BEHAVIOR_ID: PERF_017
        BEHAVIOR: Exceptions must not prevent metric recording.
        """
        monitor = PerformanceMonitor()

        @monitor.measure()
        async def failing_async():
            await asyncio.sleep(0.05)
            raise ValueError("Test error")

        with pytest.raises(ValueError):
            await failing_async()

        # Metric should still be recorded
        assert len(monitor.metrics) == 1
        assert monitor.metrics[0].duration_ms >= 5  # Relaxed for Windows timer resolution


# ============================================================================
# H. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability tests."""

    def test_performance_metric_schema(self):
        """
        BEHAVIOR_ID: PERF_018
        BEHAVIOR: PerformanceMetric must have required fields.
        """
        metric = PerformanceMetric(
            name="test",
            duration_ms=100.0,
            timestamp=datetime.now(UTC),
            metadata={"key": "value"}
        )

        assert isinstance(metric.name, str)
        assert isinstance(metric.duration_ms, float)
        assert isinstance(metric.timestamp, datetime)
        assert isinstance(metric.metadata, dict)

    def test_measure_returns_callable(self):
        """
        BEHAVIOR_ID: PERF_019
        BEHAVIOR: measure() decorator must return callable.
        """
        monitor = PerformanceMonitor()

        decorator = monitor.measure(name="test")
        assert callable(decorator)

        @decorator
        def dummy_func():
            """Dummy function for testing decorator."""
            pass

        assert callable(dummy_func)

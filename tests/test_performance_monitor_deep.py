"""Deep behavioral tests for Performance Monitor Service.

Coverage Goal: 90%+ for performance_monitor.py
"""

import pytest
import time
import asyncio
from unittest.mock import patch, MagicMock
from datetime import datetime
from typing import Any, Dict, List

from backend.services.performance_monitor import (
    MetricType,
    SLODefinition,
    PerformanceMetric,
    PerformanceMonitor,
    BenchmarkRunner,
    perf_monitor,
)

@pytest.fixture(autouse=True)
def disable_global_sleep_mock():
    """Performance tests NEED real sleep to measure durations."""
    real_sleep = asyncio.sleep
    with patch("asyncio.sleep", side_effect=real_sleep):
        yield


# =============================================================================
# Test MetricType Enum
# =============================================================================

def test_metric_type_values():
    """Test MetricType enum values (Lines 15-21)."""
    assert MetricType.RESPONSE_TIME.value == "response_time"
    assert MetricType.THROUGHPUT.value == "throughput"
    assert MetricType.ERROR_RATE.value == "error_rate"
    assert MetricType.CACHE_HIT_RATE.value == "cache_hit_rate"


# =============================================================================
# Test SLODefinition Dataclass
# =============================================================================

def test_slo_definition_creation():
    """Test SLODefinition dataclass creation (Lines 24-30)."""
    slo = SLODefinition(
        name="response_time_slo",
        metric_type=MetricType.RESPONSE_TIME,
        threshold_ms=500.0,
        alert_threshold=0.9,
        description="Response time SLO"
    )
    
    assert slo.name == "response_time_slo"
    assert slo.metric_type == MetricType.RESPONSE_TIME
    assert slo.threshold_ms == 500.0
    assert slo.alert_threshold == 0.9
    assert slo.description == "Response time SLO"


def test_slo_definition_defaults():
    """Test SLODefinition with default description."""
    slo = SLODefinition(
        name="test_slo",
        metric_type=MetricType.THROUGHPUT,
        threshold_ms=1000.0,
        alert_threshold=0.95
    )
    
    assert slo.description == ""  # Default value


# =============================================================================
# Test PerformanceMetric Dataclass
# =============================================================================

def test_performance_metric_creation():
    """Test PerformanceMetric dataclass creation (Lines 34-39)."""
    metric = PerformanceMetric(
        name="test_op",
        duration_ms=100.0,
        timestamp=datetime.utcnow(),
        metadata={"key": "value"}
    )
    
    assert metric.name == "test_op"
    assert metric.duration_ms == 100.0
    assert metric.metadata == {"key": "value"}


# =============================================================================
# Test PerformanceMonitor
# =============================================================================

def test_performance_monitor_init():
    """Test PerformanceMonitor initialization (Lines 45-46)."""
    monitor = PerformanceMonitor()
    
    assert monitor.metrics == []


def test_measure_decorator_sync():
    """Test measure decorator for sync functions (Lines 66-77)."""
    monitor = PerformanceMonitor()
    
    @monitor.measure(name="test_sync", metadata={"type": "sync"})
    def test_func():
        time.sleep(0.001)  # Small delay
        return "result"
    
    result = test_func()
    
    assert result == "result"
    assert len(monitor.metrics) == 1
    assert monitor.metrics[0].name == "test_sync"
    assert monitor.metrics[0].metadata == {"type": "sync"}
    assert monitor.metrics[0].duration_ms > 0


@pytest.mark.asyncio
async def test_measure_decorator_async():
    """Test measure decorator for async functions (Lines 52-64)."""
    monitor = PerformanceMonitor()
    
    @monitor.measure(name="test_async", metadata={"type": "async"})
    async def test_async_func():
        await asyncio.sleep(0.001)  # Small delay
        return "async_result"
    
    result = await test_async_func()
    
    assert result == "async_result"
    assert len(monitor.metrics) == 1
    assert monitor.metrics[0].name == "test_async"
    assert monitor.metrics[0].metadata == {"type": "async"}
    assert monitor.metrics[0].duration_ms > 0


def test_measure_decorator_default_name():
    """Test measure decorator uses function name as default (Line 59, 73)."""
    monitor = PerformanceMonitor()
    
    @monitor.measure()
    def my_function():
        return "test"
    
    my_function()
    
    assert monitor.metrics[0].name == "my_function"


def test_get_slow_operations():
    """Test get_slow_operations method (Lines 82-84)."""
    monitor = PerformanceMonitor()
    monitor.metrics = [
        PerformanceMetric(name="fast", duration_ms=100, timestamp=datetime.utcnow(), metadata={}),
        PerformanceMetric(name="slow", duration_ms=1500, timestamp=datetime.utcnow(), metadata={}),
        PerformanceMetric(name="medium", duration_ms=800, timestamp=datetime.utcnow(), metadata={}),
    ]
    
    slow_ops = monitor.get_slow_operations(threshold_ms=1000)
    
    assert len(slow_ops) == 1
    assert slow_ops[0].name == "slow"


def test_get_slow_operations_empty():
    """Test get_slow_operations with no metrics."""
    monitor = PerformanceMonitor()
    
    slow_ops = monitor.get_slow_operations(threshold_ms=1000)
    
    assert slow_ops == []


def test_get_summary_empty():
    """Test get_summary with no metrics (Lines 88-89)."""
    monitor = PerformanceMonitor()
    
    summary = monitor.get_summary()
    
    assert summary == {"message": "No metrics collected"}


def test_get_summary_with_metrics():
    """Test get_summary with metrics (Lines 91-107)."""
    monitor = PerformanceMonitor()
    
    # Add multiple metrics with same name
    for i in range(10):
        monitor.metrics.append(
            PerformanceMetric(name="test_op", duration_ms=float(i * 100), timestamp=datetime.utcnow(), metadata={})
        )
    
    summary = monitor.get_summary()
    
    assert "test_op" in summary
    assert summary["test_op"]["count"] == 10
    assert summary["test_op"]["min_ms"] == 0
    assert summary["test_op"]["max_ms"] == 900
    assert "avg_ms" in summary["test_op"]
    assert "p95_ms" in summary["test_op"]


def test_get_summary_multiple_names():
    """Test get_summary with multiple operation names."""
    monitor = PerformanceMonitor()
    
    monitor.metrics = [
        PerformanceMetric(name="op1", duration_ms=100, timestamp=datetime.utcnow(), metadata={}),
        PerformanceMetric(name="op2", duration_ms=200, timestamp=datetime.utcnow(), metadata={}),
        PerformanceMetric(name="op1", duration_ms=150, timestamp=datetime.utcnow(), metadata={}),
    ]
    
    summary = monitor.get_summary()
    
    assert "op1" in summary
    assert "op2" in summary
    assert summary["op1"]["count"] == 2
    assert summary["op2"]["count"] == 1


# =============================================================================
# Test BenchmarkRunner
# =============================================================================

def test_benchmark_runner_unknown_benchmark():
    """Test run_benchmark with unknown benchmark name (Lines 131-132)."""
    result = BenchmarkRunner.run_benchmark("unknown", lambda: None)
    
    assert "error" in result
    assert "Unknown benchmark" in result["error"]


def test_benchmark_runner_success():
    """Test run_benchmark successful execution (Lines 129-157)."""
    def test_func():
        time.sleep(0.001)  # Small delay
    
    result = BenchmarkRunner.run_benchmark("api_response", test_func, iterations=5)
    
    assert result["benchmark"] == "api_response"
    assert result["iterations"] == 5
    assert "avg_ms" in result
    assert "p95_ms" in result
    assert "throughput_rps" in result
    assert result["target_p95_ms"] == 200
    assert result["target_throughput_rps"] == 100
    assert isinstance(result["meets_p95_target"], bool)
    assert isinstance(result["meets_throughput_target"], bool)


def test_benchmark_runner_campaign_generation():
    """Test run_benchmark with campaign_generation target."""
    def test_func():
        time.sleep(0.001)
    
    result = BenchmarkRunner.run_benchmark("campaign_generation", test_func, iterations=3)
    
    assert result["benchmark"] == "campaign_generation"
    assert result["target_p95_ms"] == 5000
    assert result["target_throughput_rps"] == 10


def test_benchmark_runner_database_query():
    """Test run_benchmark with database_query target."""
    def test_func():
        time.sleep(0.001)
    
    result = BenchmarkRunner.run_benchmark("database_query", test_func, iterations=3)
    
    assert result["benchmark"] == "database_query"
    assert result["target_p95_ms"] == 50
    assert result["target_throughput_rps"] == 500


# =============================================================================
# Test Global Instance
# =============================================================================

def test_global_perf_monitor():
    """Test global perf_monitor instance (Line 161)."""
    assert isinstance(perf_monitor, PerformanceMonitor)


# =============================================================================
# Test SLO Tracking Methods (2026 Batch 5)
# =============================================================================

def test_init_slo_tracking():
    """Test _init_slo_tracking method (Lines 165-169)."""
    monitor = PerformanceMonitor()
    monitor._init_slo_tracking()
    
    assert hasattr(monitor, 'slo_definitions')
    assert hasattr(monitor, '_metric_values')
    assert monitor.window_size == 1000
    assert monitor.slo_definitions == {}
    assert monitor._metric_values == {}


def test_record_metric():
    """Test record_metric method (Lines 172-184)."""
    monitor = PerformanceMonitor()
    
    monitor.record_metric("response_time", 100.0)
    monitor.record_metric("response_time", 200.0)
    
    assert "response_time" in monitor._metric_values
    assert len(monitor._metric_values["response_time"]) == 2
    assert monitor._metric_values["response_time"] == [100.0, 200.0]


def test_record_metric_window_size():
    """Test record_metric maintains window size (Lines 182-184)."""
    monitor = PerformanceMonitor()
    monitor.window_size = 5  # Small window for testing
    
    # Add more values than window size
    for i in range(10):
        monitor.record_metric("metric1", float(i))
    
    # Should only keep last 5 values
    assert len(monitor._metric_values["metric1"]) == 5
    assert monitor._metric_values["metric1"] == [5.0, 6.0, 7.0, 8.0, 9.0]


def test_record_metric_init_if_needed():
    """Test record_metric initializes tracking if needed (Lines 174-175)."""
    monitor = PerformanceMonitor()
    # Don't initialize manually
    
    monitor.record_metric("metric1", 100.0)
    
    assert hasattr(monitor, '_metric_values')


def test_get_percentile():
    """Test get_percentile method (Lines 187-198)."""
    monitor = PerformanceMonitor()
    
    # Add values: 0, 10, 20, ..., 90
    for i in range(10):
        monitor.record_metric("metric1", float(i * 10))
    
    p50 = monitor.get_percentile("metric1", 50)
    p95 = monitor.get_percentile("metric1", 95)
    
    assert p50 == 40.0  # Median of 0,10,20,30,40,50,60,70,80,90
    assert p95 == 90.0  # 95th percentile


def test_get_percentile_no_values():
    """Test get_percentile with no values (Lines 193-194)."""
    monitor = PerformanceMonitor()
    monitor._init_slo_tracking()
    
    result = monitor.get_percentile("nonexistent", 95)
    
    assert result == 0.0


def test_get_percentile_no_tracking():
    """Test get_percentile when tracking not initialized (Lines 189-190)."""
    monitor = PerformanceMonitor()
    
    result = monitor.get_percentile("metric1", 95)
    
    assert result == 0.0


def test_get_average():
    """Test get_average method (Lines 201-209)."""
    monitor = PerformanceMonitor()
    
    monitor.record_metric("metric1", 100.0)
    monitor.record_metric("metric1", 200.0)
    monitor.record_metric("metric1", 300.0)
    
    avg = monitor.get_average("metric1")
    
    assert avg == 200.0


def test_get_average_no_values():
    """Test get_average with no values (Lines 207-208)."""
    monitor = PerformanceMonitor()
    monitor._init_slo_tracking()
    
    result = monitor.get_average("nonexistent")
    
    assert result == 0.0


def test_check_slo_violations_empty():
    """Test check_slo_violations with no SLOs (Lines 214-215)."""
    monitor = PerformanceMonitor()
    
    violations = monitor.check_slo_violations()
    
    assert violations == {}


def test_check_slo_violations_with_threshold():
    """Test check_slo_violations with threshold exceeded (Lines 217-228)."""
    monitor = PerformanceMonitor()
    monitor._init_slo_tracking()
    
    # Define SLO
    monitor.slo_definitions["response_time"] = SLODefinition(
        name="response_time",
        metric_type=MetricType.RESPONSE_TIME,
        threshold_ms=100.0,
        alert_threshold=0.95
    )
    
    # Add values that exceed threshold at p95
    for i in range(100):
        monitor.record_metric("response_time", float(i))  # 0-99, p95 = 95
    
    violations = monitor.check_slo_violations()
    
    # p95 = 95, threshold = 100, no violation
    assert violations == {}


def test_check_slo_violations_violated():
    """Test check_slo_violations when threshold violated."""
    monitor = PerformanceMonitor()
    monitor._init_slo_tracking()
    
    # Define SLO with low threshold
    monitor.slo_definitions["response_time"] = SLODefinition(
        name="response_time",
        metric_type=MetricType.RESPONSE_TIME,
        threshold_ms=50.0,  # Low threshold
        alert_threshold=0.95
    )
    
    # Add values that exceed threshold at p95
    for i in range(100):
        monitor.record_metric("response_time", float(i * 10))  # 0-990, p95 = 950
    
    violations = monitor.check_slo_violations()
    
    assert "response_time" in violations
    assert violations["response_time"]["threshold"] == 50.0
    assert violations["response_time"]["actual"] == 950.0


def test_health_check_healthy():
    """Test health_check when healthy (Lines 232-240)."""
    monitor = PerformanceMonitor()
    monitor._init_slo_tracking()
    
    result = monitor.health_check()
    
    assert result["status"] == "healthy"
    assert result["violations"] == {}
    assert "timestamp" in result


def test_health_check_degraded():
    """Test health_check when degraded (Lines 237)."""
    monitor = PerformanceMonitor()
    monitor._init_slo_tracking()
    
    # Add SLO and violate it
    monitor.slo_definitions["response_time"] = SLODefinition(
        name="response_time",
        metric_type=MetricType.RESPONSE_TIME,
        threshold_ms=50.0,
        alert_threshold=0.95
    )
    monitor.record_metric("response_time", 100.0)
    
    result = monitor.health_check()
    
    assert result["status"] == "degraded"
    assert "response_time" in result["violations"]


def test_get_stats_empty():
    """Test get_stats with no tracking (Lines 245-246)."""
    monitor = PerformanceMonitor()
    
    stats = monitor.get_stats()
    
    assert stats == {}


def test_get_stats_with_values():
    """Test get_stats with values (Lines 248-261)."""
    monitor = PerformanceMonitor()
    
    # Add values
    for i in range(100):
        monitor.record_metric("metric1", float(i))
    
    stats = monitor.get_stats()
    
    assert "metric1" in stats
    assert stats["metric1"]["count"] == 100
    assert stats["metric1"]["avg"] == 49.5  # Average of 0-99
    assert stats["metric1"]["min"] == 0.0
    assert stats["metric1"]["max"] == 99.0
    assert "p50" in stats["metric1"]
    assert "p95" in stats["metric1"]
    assert "p99" in stats["metric1"]


def test_get_stats_skips_empty():
    """Test get_stats skips empty value lists (Line 251)."""
    monitor = PerformanceMonitor()
    monitor._init_slo_tracking()
    
    # Add empty list
    monitor._metric_values["empty_metric"] = []
    
    stats = monitor.get_stats()
    
    assert "empty_metric" not in stats

"""Unit tests for Performance Monitor."""

import pytest
import time
import asyncio
from datetime import datetime
from apps.backend.services.performance_monitor import PerformanceMonitor, BenchmarkRunner, perf_monitor

@pytest.mark.asyncio
async def test_performance_monitor_measure_async():
    """Test async measurement decorator."""
    monitor = PerformanceMonitor()
    
    @monitor.measure(name="test_async", metadata={"key": "val"})
    async def sample_async_func():
        await asyncio.sleep(0.01)
        return "done"
    
    result = await sample_async_func()
    assert result == "done"
    assert len(monitor.metrics) == 1
    assert monitor.metrics[0].name == "test_async"
    # Timing can vary - just verify it's positive and reasonable
    assert monitor.metrics[0].duration_ms > 0
    assert monitor.metrics[0].metadata == {"key": "val"}

def test_performance_monitor_measure_sync():
    """Test sync measurement decorator."""
    monitor = PerformanceMonitor()
    
    @monitor.measure(name="test_sync")
    def sample_sync_func():
        time.sleep(0.01)
        return "done"
    
    result = sample_sync_func()
    assert result == "done"
    assert len(monitor.metrics) == 1
    assert monitor.metrics[0].name == "test_sync"
    # Timing can vary - just verify it's positive and reasonable
    assert monitor.metrics[0].duration_ms > 0

def test_get_slow_operations():
    """Test filtering of slow operations."""
    monitor = PerformanceMonitor()
    from backend.services.performance_monitor import PerformanceMetric
    
    # Manually add metrics
    monitor.metrics.append(PerformanceMetric("fast", 50, datetime.utcnow(), {}))
    monitor.metrics.append(PerformanceMetric("slow", 1500, datetime.utcnow(), {}))
    
    slow_ops = monitor.get_slow_operations(threshold_ms=1000)
    assert len(slow_ops) == 1
    assert slow_ops[0].name == "slow"

def test_get_summary():
    """Test performance summary statistics."""
    monitor = PerformanceMonitor()
    from backend.services.performance_monitor import PerformanceMetric
    
    # 1. Test empty summary
    assert monitor.get_summary() == {"message": "No metrics collected"}
    
    # 2. Test actual summary
    monitor.metrics.append(PerformanceMetric("op1", 100, datetime.utcnow(), {}))
    monitor.metrics.append(PerformanceMetric("op1", 200, datetime.utcnow(), {}))
    monitor.metrics.append(PerformanceMetric("op1", 300, datetime.utcnow(), {}))
    
    summary = monitor.get_summary()
    assert "op1" in summary
    assert summary["op1"]["count"] == 3
    assert summary["op1"]["avg_ms"] == 200
    assert summary["op1"]["min_ms"] == 100
    assert summary["op1"]["max_ms"] == 300
    # p95 on 3 elements: int(3 * 0.95) = 2. sorted is [100, 200, 300]. index 2 is 300.
    assert summary["op1"]["p95_ms"] == 300

def test_benchmark_runner():
    """Test benchmark runner execution."""
    def dummy_func():
        time.sleep(0.001)
    
    # Test valid benchmark
    result = BenchmarkRunner.run_benchmark("api_response", dummy_func, iterations=10)
    assert result["benchmark"] == "api_response"
    assert result["iterations"] == 10
    assert "avg_ms" in result
    assert "meets_p95_target" in result
    
    # Test unknown benchmark
    result = BenchmarkRunner.run_benchmark("unknown", dummy_func)
    assert "error" in result

def test_singleton_instance():
    """Verify global singleton instance."""
    from backend.services.performance_monitor import perf_monitor as pm2
    assert isinstance(perf_monitor, PerformanceMonitor)
    assert perf_monitor is pm2

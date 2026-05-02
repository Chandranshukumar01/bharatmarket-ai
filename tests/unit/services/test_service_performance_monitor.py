"""Elite tests for performance_monitor - Industrial-grade coverage."""

import pytest

import time
import asyncio
from datetime import datetime


@pytest.mark.unit
class TestPerformanceMonitor:
    """Elite tests for Performance Monitor."""

    @pytest.mark.unit
    def test_performance_monitor_initialization(self):
        """Test performance monitor initialization."""
        from backend.core.observability.performance import PerformanceMonitor

        monitor = PerformanceMonitor()

        assert monitor is not None
        assert monitor.metrics == []

    @pytest.mark.unit
    def test_measure_decorator_sync(self):
        """Test measuring synchronous function execution."""
        from backend.core.observability.performance import PerformanceMonitor

        monitor = PerformanceMonitor()

        @monitor.measure(name="test_operation", metadata={"test": True})
        def sample_function():
            time.sleep(0.001)  # Small delay for measurement
            return "result"

        result = sample_function()

        assert result == "result"
        assert len(monitor.metrics) == 1
        assert monitor.metrics[0].name == "test_operation"
        assert monitor.metrics[0].metadata == {"test": True}
        assert monitor.metrics[0].duration_ms > 0

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_measure_decorator_async(self):
        """Test measuring asynchronous function execution."""
        from backend.core.observability.performance import PerformanceMonitor

        monitor = PerformanceMonitor()

        @monitor.measure(name="async_operation")
        async def async_function():
            await asyncio.sleep(0.001)
            return "async_result"

        result = await async_function()

        assert result == "async_result"
        assert len(monitor.metrics) == 1
        assert monitor.metrics[0].name == "async_operation"
        assert monitor.metrics[0].duration_ms > 0

    @pytest.mark.unit
    def test_get_slow_operations(self):
        """Test retrieving slow operations."""
        from backend.core.observability.performance import (
            PerformanceMonitor,
            PerformanceMetric,
        )

        monitor = PerformanceMonitor()

        # Add metrics
        monitor.metrics = [
            PerformanceMetric(
                name="fast", duration_ms=50, timestamp=datetime.utcnow(), metadata={}
            ),
            PerformanceMetric(
                name="slow", duration_ms=1500, timestamp=datetime.utcnow(), metadata={}
            ),
            PerformanceMetric(
                name="very_slow",
                duration_ms=2500,
                timestamp=datetime.utcnow(),
                metadata={},
            ),
        ]

        slow_ops = monitor.get_slow_operations(threshold_ms=1000)

        assert len(slow_ops) == 2
        assert slow_ops[0].name == "slow"
        assert slow_ops[1].name == "very_slow"

    @pytest.mark.unit
    def test_get_summary(self):
        """Test getting performance summary."""
        from backend.core.observability.performance import (
            PerformanceMonitor,
            PerformanceMetric,
        )

        monitor = PerformanceMonitor()

        # Add sample metrics
        monitor.metrics = [
            PerformanceMetric(
                name="op1", duration_ms=100, timestamp=datetime.utcnow(), metadata={}
            ),
            PerformanceMetric(
                name="op1", duration_ms=200, timestamp=datetime.utcnow(), metadata={}
            ),
            PerformanceMetric(
                name="op2", duration_ms=300, timestamp=datetime.utcnow(), metadata={}
            ),
        ]

        summary = monitor.get_summary()

        # Summary is organized by metric name with specific fields
        assert "op1" in summary
        assert "op2" in summary
        assert summary["op1"]["count"] == 2
        assert summary["op2"]["count"] == 1
        assert "avg_ms" in summary["op1"]
        assert "min_ms" in summary["op1"]
        assert "max_ms" in summary["op1"]
        assert "p95_ms" in summary["op1"]
        assert summary["op1"]["avg_ms"] == 150.0  # (100+200)/2
        assert summary["op1"]["min_ms"] == 100.0
        assert summary["op1"]["max_ms"] == 200.0

    @pytest.mark.unit
    def test_get_summary_empty(self):
        """Test getting summary with no metrics."""
        from backend.core.observability.performance import PerformanceMonitor

        monitor = PerformanceMonitor()

        summary = monitor.get_summary()

        assert summary["message"] == "No metrics collected"

    @pytest.mark.unit
    def test_calculate_percentile(self):
        """Test percentile calculation function."""
        from backend.core.observability.performance import calculate_percentile

        values = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90]

        p50 = calculate_percentile(values, 50)
        p95 = calculate_percentile(values, 95)

        assert p50 == 40  # Index 4
        assert p95 == 90  # Index 9

    @pytest.mark.unit
    def test_slo_definition(self):
        """Test SLO definition creation."""
        from backend.core.observability.performance import SLODefinition, MetricType

        slo = SLODefinition(
            name="response_time_slo",
            metric=MetricType.RESPONSE_TIME,
            threshold_ms=200.0,
            alert_threshold=0.95,
            description="Response time should be under 200ms",
        )

        assert slo.name == "response_time_slo"
        assert slo.metric == MetricType.RESPONSE_TIME
        assert slo.threshold_ms == 200.0
        assert slo.alert_threshold == 0.95

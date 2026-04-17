"""Elite tests for Observability Metrics - Production telemetry.

Tests for MetricsCollector covering:
- Metric recording (latency, errors, throughput)
- Histogram bucketing (p50, p95, p99)
- Counter incrementing
- Gauge updates
- Label/attribute handling
- Export formatting (Prometheus)

Critical for production monitoring and SLO tracking.
"""

import pytest
from unittest.mock import MagicMock, patch
from datetime import datetime, timezone
import time


@pytest.mark.unit
@pytest.mark.critical
class TestMetricRecording:
    """Elite tests for metric recording."""
    
    @pytest.mark.unit
    def test_record_latency_histogram(self):
        """CRITICAL: Latency recorded in histogram with buckets.
        
        Observability: p50, p95, p99 calculation.
        """
        from backend.observability.metrics import MetricsCollector
        
        collector = MetricsCollector()
        
        # Record latencies
        for latency in [100, 150, 200, 250, 300, 400, 500, 600, 700, 950]:
            collector.record_latency(
                metric_name="prediction_api_latency_ms",
                value=latency,
                labels={"endpoint": "/predictions/festival"},
            )
        
        # Get histogram
        histogram = collector.get_histogram("prediction_api_latency_ms")
        
        assert histogram.count == 10
        assert histogram.sum == 4150  # Sum of all values
        # p95 should be around 950ms (with proper bucketing)
    
    @pytest.mark.unit
    def test_increment_counter(self):
        """CRITICAL: Counter increments for event counting.
        
        Observability: Request count, error count.
        """
        from backend.observability.metrics import MetricsCollector
        
        collector = MetricsCollector()
        
        # Increment counter
        collector.increment_counter(
            metric_name="prediction_requests_total",
            labels={"city": "mumbai", "status": "success"},
        )
        collector.increment_counter(
            metric_name="prediction_requests_total",
            labels={"city": "mumbai", "status": "success"},
        )
        
        counter = collector.get_counter("prediction_requests_total")
        
        assert counter.value == 2
        assert counter.labels["city"] == "mumbai"
    
    @pytest.mark.unit
    def test_update_gauge(self):
        """HIGH: Gauge updates for current values.
        
        Observability: Queue depth, active connections.
        """
        from backend.observability.metrics import MetricsCollector
        
        collector = MetricsCollector()
        
        collector.update_gauge(
            metric_name="active_prediction_requests",
            value=5,
        )
        
        gauge = collector.get_gauge("active_prediction_requests")
        
        assert gauge.value == 5
        
        # Update to new value
        collector.update_gauge(
            metric_name="active_prediction_requests",
            value=3,
        )
        
        assert gauge.value == 3


@pytest.mark.unit
@pytest.mark.critical
class TestHistogramPercentiles:
    """Elite tests for histogram percentile calculation."""
    
    @pytest.mark.unit
    def test_calculate_p95_latency(self):
        """CRITICAL: p95 latency calculated correctly.
        
        SLO tracking: p95 < 500ms requirement.
        """
        from backend.observability.metrics import MetricsCollector
        
        collector = MetricsCollector()
        
        # Add 100 latencies, mostly under 500ms, few outliers
        latencies = [100] * 90 + [600, 700, 800, 900, 1000, 1100, 1200, 1300, 1400, 1500]
        
        for latency in latencies:
            collector.record_latency(
                metric_name="api_latency",
                value=latency,
            )
        
        p95 = collector.get_percentile("api_latency", percentile=0.95)
        
        # p95 should be around 1500ms (95th of 100 = 95th value = 1500)
        assert p95 >= 900  # At least in the outlier range
    
    @pytest.mark.unit
    def test_calculate_p99_latency(self):
        """HIGH: p99 latency for strict SLO tracking.
        
        SLO tracking: p99 < 1000ms requirement.
        """
        from backend.observability.metrics import MetricsCollector
        
        collector = MetricsCollector()
        
        # Add 1000 latencies
        latencies = [100] * 990 + list(range(1000, 1010))  # 990 at 100ms, 10 outliers
        
        for latency in latencies:
            collector.record_latency("api_latency", latency)
        
        p99 = collector.get_percentile("api_latency", percentile=0.99)
        
        # p99 should be in outlier range
        assert p99 >= 1000


@pytest.mark.unit
@pytest.mark.high
class TestMetricLabels:
    """Elite tests for metric labels/dimensions."""
    
    @pytest.mark.unit
    def test_labels_add_dimensionality(self):
        """HIGH: Labels enable filtering by dimension.
        
        Observability: City, endpoint, status breakdown.
        """
        from backend.observability.metrics import MetricsCollector
        
        collector = MetricsCollector()
        
        # Record with different labels
        collector.increment_counter(
            "requests_total",
            labels={"city": "mumbai", "endpoint": "/predict"},
        )
        collector.increment_counter(
            "requests_total",
            labels={"city": "delhi", "endpoint": "/predict"},
        )
        
        # Get metrics by label
        mumbai_counter = collector.get_counter("requests_total", labels={"city": "mumbai"})
        delhi_counter = collector.get_counter("requests_total", labels={"city": "delhi"})
        
        assert mumbai_counter.value == 1
        assert delhi_counter.value == 1
    
    @pytest.mark.unit
    def test_label_cardinality_limit(self):
        """HIGH: Limit on label cardinality (prevent explosion).
        
        Safety: Prevent memory exhaustion from high-cardinality labels.
        """
        from backend.observability.metrics import MetricsCollector
        
        collector = MetricsCollector(max_label_cardinality=100)
        
        # Try to create many unique label combinations
        for i in range(150):  # Exceeds limit
            collector.increment_counter(
                "requests_total",
                labels={"user_id": f"user_{i}"},  # High cardinality
            )
        
        # Should have limited unique series
        series_count = collector.get_series_count("requests_total")
        assert series_count <= 100


@pytest.mark.unit
@pytest.mark.high
class TestMetricExport:
    """Elite tests for metric export formats."""
    
    @pytest.mark.unit
    def test_export_prometheus_format(self):
        """HIGH: Export in Prometheus text format.
        
        Integration: Prometheus scraping.
        """
        from backend.observability.metrics import MetricsCollector
        
        collector = MetricsCollector()
        
        collector.increment_counter(
            "prediction_requests_total",
            labels={"city": "mumbai"},
        )
        collector.record_latency(
            "prediction_latency_ms",
            value=200,
        )
        
        prometheus_output = collector.export_prometheus_format()
        
        assert "prediction_requests_total" in prometheus_output
        assert "prediction_latency_ms" in prometheus_output
        assert "# HELP" in prometheus_output
        assert "# TYPE" in prometheus_output
    
    @pytest.mark.unit
    def test_export_json_format(self):
        """MEDIUM: Export in JSON for API consumption.
        
        Integration: Dashboard APIs.
        """
        from backend.observability.metrics import MetricsCollector
        
        collector = MetricsCollector()
        
        collector.increment_counter("errors_total", value=5)
        
        json_output = collector.export_json()
        
        assert "errors_total" in str(json_output)
        assert json_output["errors_total"]["value"] == 5


@pytest.mark.unit
@pytest.mark.medium
class TestMetricRetention:
    """Elite tests for metric retention and cleanup."""
    
    @pytest.mark.unit
    def test_old_metrics_expired(self):
        """MEDIUM: Old metrics cleaned up after retention period.
        
        Resource management: Prevent unbounded growth.
        """
        from backend.observability.metrics import MetricsCollector
        
        collector = MetricsCollector(retention_seconds=3600)  # 1 hour
        
        # Add old metric
        with patch("time.time") as mock_time:
            mock_time.return_value = time.time() - 7200  # 2 hours ago
            collector.increment_counter("old_metric")
        
        # Try to get (should be expired)
        result = collector.get_counter("old_metric")
        
        assert result is None or result.value == 0

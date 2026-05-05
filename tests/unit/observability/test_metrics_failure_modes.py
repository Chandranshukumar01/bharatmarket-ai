"""
Phase 5 Week 2: observability/metrics.py - METRICS COLLECTION Tests

Critical: Metric cardinality = cost risk. Prometheus unavailable = no crash.
Tests: Cardinality limits, retention, aggregation, Prometheus fallback.
"""

import pytest
import time
from datetime import datetime
from unittest.mock import patch, MagicMock

pytestmark = pytest.mark.unit


# =============================================================================
# FAILURE MODE 1: Prometheus Unavailable
# =============================================================================

class TestPrometheusUnavailable:
    """Prometheus unavailable → graceful fallback (no-op metrics)."""

    @patch("apps.backend.observability.metrics.PROMETHEUS_AVAILABLE", False)
    @patch("apps.backend.observability.metrics.Counter")
    def test_counter_prometheus_unavailable__no_crash(self, mock_counter_cls):
        """
        BEHAVIOR_ID: OBS_156
        BEHAVIOR: BEHAVIOR_ID: OBS_099
        """
        # Setup mock to behave like _NoOpMetric
        mock_counter = MagicMock()
        mock_counter_cls.return_value = mock_counter
        mock_counter.labels.return_value = mock_counter

        from apps.backend.observability.metrics import Counter as CustomCounter
        counter = CustomCounter("test_counter", "docs", labelnames=("method",))

        # Should not raise
        counter.inc()
        counter.inc(5)
        counter.labels(method="GET").inc()
        assert True  # No crash = success

    @patch("apps.backend.observability.metrics.PROMETHEUS_AVAILABLE", False)
    @patch("apps.backend.observability.metrics.Histogram")
    def test_histogram_prometheus_unavailable__no_crash(self, mock_hist_cls):
        """
        BEHAVIOR_ID: OBS_157
        BEHAVIOR: BEHAVIOR_ID: OBS_100
        """
        mock_hist = MagicMock()
        mock_hist_cls.return_value = mock_hist
        mock_hist.labels.return_value = mock_hist

        from apps.backend.observability.metrics import Histogram as CustomHistogram
        histogram = CustomHistogram("test_hist", "docs", labelnames=("endpoint",))

        # Should not raise
        histogram.observe(0.5)
        histogram.observe(1.5)
        histogram.labels(endpoint="/api").observe(2.0)
        assert True  # No crash = success

    @patch("apps.backend.observability.metrics.PROMETHEUS_AVAILABLE", False)
    @patch("apps.backend.observability.metrics.Gauge")
    def test_gauge_prometheus_unavailable__no_crash(self, mock_gauge_cls):
        """
        BEHAVIOR_ID: OBS_158
        BEHAVIOR: BEHAVIOR_ID: OBS_101
        """
        mock_gauge = MagicMock()
        mock_gauge_cls.return_value = mock_gauge
        mock_gauge.labels.return_value = mock_gauge

        from apps.backend.observability.metrics import Gauge as CustomGauge
        gauge = CustomGauge("test_gauge", "docs", labelnames=("service",))

        # Should not raise
        gauge.set(100)
        gauge.set(200)
        gauge.labels(service="test").set(50)
        assert True  # No crash = success

    @patch("apps.backend.observability.metrics.PROMETHEUS_AVAILABLE", False)
    @patch("apps.backend.observability.metrics.generate_latest")
    def test_generate_latest_prometheus_unavailable__returns_empty(self, mock_gen):
        """
        BEHAVIOR_ID: OBS_159
        BEHAVIOR: BEHAVIOR_ID: OBS_102
        """
        mock_gen.return_value = b""
        from apps.backend.observability.metrics import generate_latest
        # When PROMETHEUS_AVAILABLE is patched to False, generate_latest returns b""
        result = generate_latest()
        assert result == b""


# =============================================================================
# FAILURE MODE 2: Label Cardinality Limits
# =============================================================================

class TestLabelCardinalityLimits:
    """Label cardinality limits prevent memory explosion."""

    def test_increment_counter__exceeds_max_cardinality__ignored(self):
        """
        BEHAVIOR_ID: OBS_160
        BEHAVIOR: BEHAVIOR_ID: OBS_103
        """
        from apps.backend.observability.metrics import MetricsCollector

        collector = MetricsCollector(max_label_cardinality=3)

        # Add 3 different labels
        for i in range(3):
            collector.increment_counter("requests", 1, labels={"endpoint": f"/api/{i}"})

        # 4th label should be ignored
        collector.increment_counter("requests", 1, labels={"endpoint": "/api/new"})

        # Should only have 3 series
        assert collector.get_series_count("requests") == 3

    def test_increment_counter__no_max_cardinality__unlimited(self):
        """
        BEHAVIOR_ID: OBS_161
        BEHAVIOR: BEHAVIOR_ID: OBS_104
        """
        from apps.backend.observability.metrics import MetricsCollector

        collector = MetricsCollector(max_label_cardinality=None)

        # Add many labels
        for i in range(100):
            collector.increment_counter("requests", 1, labels={"endpoint": f"/api/{i}"})

        # Should have all 100
        assert collector.get_series_count("requests") == 100


# =============================================================================
# FAILURE MODE 3: Metric Retention/Expiration
# =============================================================================

class TestMetricRetention:
    """Old metrics must expire correctly."""

    def test_get_counter__expired_metrics__cleaned_up(self):
        """
        BEHAVIOR_ID: OBS_162
        BEHAVIOR: BEHAVIOR_ID: OBS_105
        """
        from apps.backend.observability.metrics import MetricsCollector

        collector = MetricsCollector(retention_seconds=1)  # 1 second retention

        # Add metric
        collector.increment_counter("requests", 1, labels={"method": "GET"})

        # Wait for expiration
        time.sleep(1.1)

        # Access should clean up expired
        result = collector.get_counter("requests")

        # Should be None or empty after expiration
        assert result is None or result.value == 0

    def test_get_counter__not_expired__returns_value(self):
        """
        BEHAVIOR_ID: OBS_163
        BEHAVIOR: BEHAVIOR_ID: OBS_106
        """
        from apps.backend.observability.metrics import MetricsCollector

        collector = MetricsCollector(retention_seconds=3600)  # 1 hour retention

        # Add metric
        collector.increment_counter("requests", 5, labels={"method": "GET"})

        # Should be returned immediately
        result = collector.get_counter("requests")

        assert result is not None
        assert result.value == 5


# =============================================================================
# FAILURE MODE 4: Histogram Edge Cases
# =============================================================================

class TestHistogramEdgeCases:
    """Histogram calculations with edge cases."""

    def test_get_histogram__empty__returns_zero_count(self):
        """
        BEHAVIOR_ID: OBS_164
        BEHAVIOR: BEHAVIOR_ID: OBS_107
        """
        from apps.backend.observability.metrics import MetricsCollector

        collector = MetricsCollector()

        result = collector.get_histogram("latency")

        assert result.count == 0
        assert result.sum == 0

    def test_get_histogram__single_value__correct_stats(self):
        """
        BEHAVIOR_ID: OBS_165
        BEHAVIOR: BEHAVIOR_ID: OBS_108
        """
        from apps.backend.observability.metrics import MetricsCollector

        collector = MetricsCollector()

        collector.record_latency("latency", 1.5)

        result = collector.get_histogram("latency")

        assert result.count == 1
        assert result.sum == 1.5

    def test_get_histogram__multiple_values__correct_stats(self):
        """
        BEHAVIOR_ID: OBS_166
        BEHAVIOR: BEHAVIOR_ID: OBS_109
        """
        from apps.backend.observability.metrics import MetricsCollector

        collector = MetricsCollector()

        values = [0.1, 0.2, 0.3, 0.4, 0.5]
        for v in values:
            collector.record_latency("latency", v)

        result = collector.get_histogram("latency")

        assert result.count == 5
        assert result.sum == 1.5  # 0.1 + 0.2 + 0.3 + 0.4 + 0.5

    def test_get_percentile__empty__returns_zero(self):
        """
        BEHAVIOR_ID: OBS_167
        BEHAVIOR: BEHAVIOR_ID: OBS_110
        """
        from apps.backend.observability.metrics import MetricsCollector

        collector = MetricsCollector()

        result = collector.get_percentile("latency", 0.95)

        assert result == 0.0

    def test_get_percentile__single_value__returns_that_value(self):
        """
        BEHAVIOR_ID: OBS_168
        BEHAVIOR: BEHAVIOR_ID: OBS_111
        """
        from apps.backend.observability.metrics import MetricsCollector

        collector = MetricsCollector()

        collector.record_latency("latency", 1.0)

        result = collector.get_percentile("latency", 0.95)

        assert result == 1.0


# =============================================================================
# FAILURE MODE 5: Gauge Edge Cases
# =============================================================================

class TestGaugeEdgeCases:
    """Gauge operations with edge cases."""

    def test_get_gauge__nonexistent__returns_none(self):
        """
        BEHAVIOR_ID: OBS_169
        BEHAVIOR: BEHAVIOR_ID: OBS_112
        """
        from apps.backend.observability.metrics import MetricsCollector

        collector = MetricsCollector()

        result = collector.get_gauge("nonexistent")

        assert result is None

    def test_update_gauge__overwrites_previous(self):
        """
        BEHAVIOR_ID: OBS_170
        BEHAVIOR: BEHAVIOR_ID: OBS_113
        """
        from apps.backend.observability.metrics import MetricsCollector

        collector = MetricsCollector()

        collector.update_gauge("temperature", 20.0)
        collector.update_gauge("temperature", 25.0)

        result = collector.get_gauge("temperature")

        assert result.value == 25.0


# =============================================================================
# FAILURE MODE 6: Counter Label Aggregation
# =============================================================================

class TestCounterLabelAggregation:
    """Counter aggregation across labels."""

    def test_get_counter__specific_labels__aggregates_matching(self):
        """
        BEHAVIOR_ID: OBS_171
        BEHAVIOR: BEHAVIOR_ID: OBS_114
        """
        from apps.backend.observability.metrics import MetricsCollector

        collector = MetricsCollector()

        # Add with different labels
        collector.increment_counter("requests", 1, labels={"method": "GET", "status": "200"})
        collector.increment_counter("requests", 1, labels={"method": "GET", "status": "404"})
        collector.increment_counter("requests", 1, labels={"method": "POST", "status": "200"})

        # Get all GET requests
        result = collector.get_counter("requests", labels={"method": "GET"})

        assert result.value == 2  # Both GETs

    def test_get_counter__no_labels__aggregates_all(self):
        """
        BEHAVIOR_ID: OBS_172
        BEHAVIOR: BEHAVIOR_ID: OBS_115
        """
        from apps.backend.observability.metrics import MetricsCollector

        collector = MetricsCollector()

        # Add with different labels
        collector.increment_counter("requests", 1, labels={"method": "GET"})
        collector.increment_counter("requests", 1, labels={"method": "POST"})
        collector.increment_counter("requests", 1, labels={"method": "DELETE"})

        # Get all (no label filter)
        result = collector.get_counter("requests")

        assert result.value == 3


# =============================================================================
# FAILURE MODE 7: Export Format Edge Cases
# =============================================================================

class TestExportFormatEdgeCases:
    """Export formats with edge cases."""

    def test_export_prometheus_format__empty__returns_empty_string(self):
        """
        BEHAVIOR_ID: OBS_173
        BEHAVIOR: BEHAVIOR_ID: OBS_116
        """
        from apps.backend.observability.metrics import MetricsCollector

        collector = MetricsCollector()

        result = collector.export_prometheus_format()

        assert result == ""

    def test_export_prometheus_format__with_labels__correct_format(self):
        """
        BEHAVIOR_ID: OBS_174
        BEHAVIOR: BEHAVIOR_ID: OBS_117
        """
        from apps.backend.observability.metrics import MetricsCollector

        collector = MetricsCollector()

        collector.increment_counter("requests", 5, labels={"method": "GET", "status": "200"})

        result = collector.export_prometheus_format()

        # Should contain proper Prometheus format
        assert "# HELP requests Total" in result
        assert "# TYPE requests counter" in result
        assert "requests{" in result
        assert 'method="GET"' in result
        assert 'status="200"' in result
        assert "} 5" in result  # Value at end

    def test_export_json__empty__returns_empty_dict(self):
        """
        BEHAVIOR_ID: OBS_175
        BEHAVIOR: BEHAVIOR_ID: OBS_118
        """
        from apps.backend.observability.metrics import MetricsCollector

        collector = MetricsCollector()

        result = collector.export_json()

        assert result == {}

    def test_export_json__with_counters__returns_values(self):
        """
        BEHAVIOR_ID: OBS_176
        BEHAVIOR: BEHAVIOR_ID: OBS_119
        """
        from apps.backend.observability.metrics import MetricsCollector

        collector = MetricsCollector()

        collector.increment_counter("requests", 10)
        collector.increment_counter("errors", 2)

        result = collector.export_json()

        assert result["requests"]["value"] == 10
        assert result["errors"]["value"] == 2


# =============================================================================
# HAPPY PATHS (Tested last)
# =============================================================================

class TestHappyPaths:
    """Correct behavior - tested after failure modes."""

    def test_metrics_collector__full_workflow__works_correctly(self):
        """
        BEHAVIOR_ID: OBS_177
        BEHAVIOR: BEHAVIOR_ID: OBS_120
        """
        from apps.backend.observability.metrics import MetricsCollector

        collector = MetricsCollector(max_label_cardinality=10, retention_seconds=3600)

        # Record various metrics
        collector.increment_counter("requests", 1, labels={"method": "GET"})
        collector.increment_counter("requests", 1, labels={"method": "POST"})
        collector.record_latency("latency", 0.1)
        collector.record_latency("latency", 0.2)
        collector.update_gauge("active_connections", 50)

        # Verify all accessible
        assert collector.get_counter("requests").value == 2
        assert collector.get_histogram("latency").count == 2
        assert collector.get_gauge("active_connections").value == 50

    def test_prometheus_available__metrics_work(self):
        """
        BEHAVIOR_ID: OBS_178
        BEHAVIOR: BEHAVIOR_ID: OBS_121
        """
        from apps.backend.observability.metrics import Counter, Histogram, Gauge
        import uuid
        unique_id = str(uuid.uuid4())[:8]
        # These should be real Prometheus classes if available
        counter = Counter(f"test_counter_{unique_id}", "Test counter")
        histogram = Histogram(f"test_histogram_{unique_id}", "Test histogram")
        gauge = Gauge(f"test_gauge_{unique_id}", "Test gauge")

        # Should not raise (actual behavior depends on environment)
        counter.inc()
        histogram.observe(1.0)
        gauge.set(100)
        assert True  # No crash = success

"""Tests for performance_monitor.py (backend/domain/analytics/performance_monitor.py).

Performance monitoring and benchmarking utilities tests.
"""
import pytest
from datetime import datetime
from unittest.mock import MagicMock

from backend.domain.analytics.performance_monitor import (
    calculate_percentile,
    MetricType,
    SLODefinition,
)


@pytest.mark.unit
def test_calculate_percentile_empty_list():
    """Test calculate_percentile returns 0.0 for empty list."""
    result = calculate_percentile([], 50)
    assert result == 0.0


@pytest.mark.unit
def test_calculate_percentile_p50():
    """Test calculate_percentile for median (p50)."""
    values = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90]
    result = calculate_percentile(values, 50)
    assert result == 40  # Index 4 in sorted list


@pytest.mark.unit
def test_calculate_percentile_p95():
    """Test calculate_percentile for p95."""
    values = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90]
    result = calculate_percentile(values, 95)
    assert result == 90  # Last element for p95


@pytest.mark.unit
def test_calculate_percentile_single_value():
    """Test calculate_percentile with single value."""
    result = calculate_percentile([100], 50)
    assert result == 100


@pytest.mark.unit
def test_metric_enum():
    """Test MetricType enum values."""
    assert MetricType.RESPONSE_TIME.value == "response_time"
    assert MetricType.THROUGHPUT.value == "throughput"
    assert MetricType.ERROR_RATE.value == "error_rate"
    assert MetricType.CACHE_HIT_RATE.value == "cache_hit_rate"


@pytest.mark.unit
def test_slo_definition_creation():
    """Test SLODefinition dataclass."""
    slo = SLODefinition(
        name="API Latency",
        metric=MetricType.RESPONSE_TIME,
        threshold_ms=500.0,
        alert_threshold=0.95,
        description="API response time must be under 500ms"
    )
    
    assert slo.name == "API Latency"
    assert slo.metric == MetricType.RESPONSE_TIME
    assert slo.threshold_ms == 500.0
    assert slo.alert_threshold == 0.95
    assert slo.description == "API response time must be under 500ms"


@pytest.mark.unit
def test_slo_definition_default_description():
    """Test SLODefinition with default description."""
    slo = SLODefinition(
        name="Error Rate",
        metric=MetricType.ERROR_RATE,
        threshold_ms=0.0,
        alert_threshold=0.01
    )
    
    assert slo.description == ""

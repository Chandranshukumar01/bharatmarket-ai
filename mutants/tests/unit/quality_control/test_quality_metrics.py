"""Tests for metrics.py (backend/quality_control/metrics.py).

Quality Control Metrics Endpoint tests.
"""
import pytest
from datetime import datetime
from unittest.mock import MagicMock

from backend.quality_control.metrics import (
    QualityMetricsExporter,
)
from backend.quality_control.control_plane import (
    QualityControlPlane, QualityViolation, ActionType
)


@pytest.mark.unit
def test_quality_metrics_exporter_init():
    """Test QualityMetricsExporter initialization."""
    exporter = QualityMetricsExporter()
    
    assert exporter.control_plane is None
    assert exporter.metric_prefix == "quality_control"


@pytest.mark.unit
def test_quality_metrics_exporter_with_control_plane():
    """Test QualityMetricsExporter with control plane."""
    mock_plane = MagicMock()
    exporter = QualityMetricsExporter(control_plane=mock_plane)
    
    assert exporter.control_plane == mock_plane


@pytest.mark.unit
def test_generate_metrics_no_control_plane():
    """Test generate_metrics without control plane."""
    exporter = QualityMetricsExporter()
    
    result = exporter.generate_metrics()
    
    assert "# HELP quality_control_violations_total" in result
    assert "# TYPE quality_control_violations_total counter" in result
    # Should not have actual values without control plane


@pytest.mark.unit
def test_generate_metrics_with_violations():
    """Test generate_metrics with violations."""
    mock_plane = MagicMock()
    
    # Create mock violations
    violation1 = MagicMock()
    violation1.severity = "critical"
    
    violation2 = MagicMock()
    violation2.severity = "high"
    
    mock_plane.violations = [violation1, violation2]
    mock_plane.decisions = []
    mock_plane.current_mode.name = "NORMAL"
    mock_plane.policies = {}
    
    exporter = QualityMetricsExporter(control_plane=mock_plane)
    result = exporter.generate_metrics()
    
    assert 'severity="critical"} 1' in result
    assert 'severity="high"} 1' in result


@pytest.mark.unit
def test_generate_metrics_system_mode():
    """Test generate_metrics includes system mode."""
    mock_plane = MagicMock()
    mock_plane.violations = []
    mock_plane.decisions = []
    mock_plane.current_mode.name = "EMERGENCY"
    mock_plane.policies = {}
    
    exporter = QualityMetricsExporter(control_plane=mock_plane)
    result = exporter.generate_metrics()
    
    assert "quality_control_system_mode" in result
    assert "EMERGENCY" in str(result) or "2" in str(result)


@pytest.mark.unit
def test_generate_metrics_with_decisions():
    """Test generate_metrics with decisions."""
    mock_plane = MagicMock()
    
    # Create mock decisions
    decision1 = MagicMock()
    decision1.action = ActionType.ALERT
    decision1.success = True
    
    decision2 = MagicMock()
    decision2.action = ActionType.BLOCK_RELEASE
    decision2.success = False
    
    mock_plane.violations = []
    mock_plane.decisions = [decision1, decision2]
    mock_plane.current_mode.name = "NORMAL"
    mock_plane.policies = {}
    
    exporter = QualityMetricsExporter(control_plane=mock_plane)
    result = exporter.generate_metrics()
    
    assert "quality_control_decisions_total" in result
    assert 'action="ALERT"' in result
    assert 'success="true"' in result


@pytest.mark.unit
def test_generate_metrics_with_policies():
    """Test generate_metrics includes policies count."""
    mock_plane = MagicMock()
    mock_plane.violations = []
    mock_plane.decisions = []
    mock_plane.current_mode.name = "NORMAL"
    mock_plane.policies = {"policy1": MagicMock(), "policy2": MagicMock()}
    
    exporter = QualityMetricsExporter(control_plane=mock_plane)
    result = exporter.generate_metrics()
    
    assert "quality_control_policies_registered" in result


@pytest.mark.unit
def test_generate_metrics_histogram():
    """Test generate_metrics includes histogram."""
    mock_plane = MagicMock()
    mock_plane.violations = []
    mock_plane.decisions = []
    mock_plane.current_mode.name = "NORMAL"
    mock_plane.policies = {}
    
    exporter = QualityMetricsExporter(control_plane=mock_plane)
    result = exporter.generate_metrics()
    
    assert "quality_control_evaluation_duration_seconds" in result
    assert "_bucket{le=\"0.1\"}" in result


@pytest.mark.unit
def test_get_health_status_no_control_plane():
    """Test get_health_status without control plane."""
    exporter = QualityMetricsExporter()
    
    result = exporter.get_health_status()
    
    assert result["status"] == "unknown"
    assert "timestamp" in result


@pytest.mark.unit
def test_get_health_status_running():
    """Test get_health_status when running."""
    mock_plane = MagicMock()
    mock_plane._running = True
    mock_plane.current_mode.name = "NORMAL"
    mock_plane.policies = {"p1": MagicMock()}
    mock_plane.violations = [MagicMock()]
    mock_plane.decisions = [MagicMock()]
    
    exporter = QualityMetricsExporter(control_plane=mock_plane)
    result = exporter.get_health_status()
    
    assert result["status"] == "healthy"
    assert result["mode"] == "NORMAL"
    assert result["policies"] == 1
    assert result["violations"] == 1
    assert result["decisions"] == 1


@pytest.mark.unit
def test_get_health_status_stopped():
    """Test get_health_status when stopped."""
    mock_plane = MagicMock()
    mock_plane._running = False
    mock_plane.current_mode.name = "DEGRADED"
    mock_plane.policies = {}
    mock_plane.violations = []
    mock_plane.decisions = []
    
    exporter = QualityMetricsExporter(control_plane=mock_plane)
    result = exporter.get_health_status()
    
    assert result["status"] == "stopped"
    assert result["mode"] == "DEGRADED"
    assert "timestamp" in result


@pytest.mark.unit
def test_generate_metrics_unknown_mode():
    """Test generate_metrics with unknown system mode."""
    mock_plane = MagicMock()
    mock_plane.violations = []
    mock_plane.decisions = []
    mock_plane.current_mode.name = "UNKNOWN_MODE"
    mock_plane.policies = {}
    
    exporter = QualityMetricsExporter(control_plane=mock_plane)
    result = exporter.generate_metrics()
    
    # Should default to 0 for unknown mode
    assert "quality_control_system_mode" in result

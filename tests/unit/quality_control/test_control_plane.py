"""Tests for control_plane.py (backend/quality_control/control_plane.py).

Quality Control Plane - Central Decision System tests.
"""
import pytest
from datetime import datetime
from unittest.mock import MagicMock

from backend.quality_control.control_plane import (
    SystemMode,
    ActionType,
    QualityViolation,
    ControlDecision,
    QualityControlPlane,
    AlertRouter,
    QualityStateMachine,
)


@pytest.mark.unit
def test_system_mode_enum():
    """Test SystemMode enum values."""
    assert SystemMode.NORMAL.name == "NORMAL"
    assert SystemMode.DEGRADED.name == "DEGRADED"
    assert SystemMode.EMERGENCY.name == "EMERGENCY"
    assert SystemMode.MAINTENANCE.name == "MAINTENANCE"


@pytest.mark.unit
def test_action_type_enum():
    """Test ActionType enum values."""
    assert ActionType.NONE.name == "NONE"
    assert ActionType.ALERT.name == "ALERT"
    assert ActionType.BLOCK_RELEASE.name == "BLOCK_RELEASE"
    assert ActionType.ROLLBACK.name == "ROLLBACK"


@pytest.mark.unit
def test_quality_violation_creation():
    """Test QualityViolation dataclass."""
    violation = QualityViolation(
        component="api_gateway",
        violation_type="high_latency",
        severity="high",
        description="API latency exceeds threshold",
        timestamp=datetime.now(),
        metrics={"latency_ms": 2500},
        suggested_action=ActionType.ALERT
    )
    
    assert violation.component == "api_gateway"
    assert violation.severity == "high"
    assert violation.suggested_action == ActionType.ALERT


@pytest.mark.unit
def test_quality_violation_default_metrics():
    """Test QualityViolation with default metrics."""
    violation = QualityViolation(
        component="database",
        violation_type="connection_pool_exhausted",
        severity="critical",
        description="DB connections exhausted",
        timestamp=datetime.now()
    )
    
    assert violation.metrics == {}
    assert violation.suggested_action == ActionType.NONE


@pytest.mark.unit
def test_control_decision_creation():
    """Test ControlDecision dataclass."""
    violation = QualityViolation(
        component="api",
        violation_type="error_rate",
        severity="high",
        description="High error rate",
        timestamp=datetime.now()
    )
    
    decision = ControlDecision(
        violation=violation,
        action=ActionType.ROLLBACK,
        reason="Error rate exceeds 5%",
        executed_at=datetime.now(),
        success=True
    )
    
    assert decision.action == ActionType.ROLLBACK
    assert decision.success is True
    assert decision.reason == "Error rate exceeds 5%"


@pytest.mark.unit
def test_control_decision_default_success():
    """Test ControlDecision with default success value."""
    violation = QualityViolation(
        component="test",
        violation_type="test",
        severity="low",
        description="Test",
        timestamp=datetime.now()
    )
    
    decision = ControlDecision(
        violation=violation,
        action=ActionType.ALERT,
        reason="Test alert",
        executed_at=datetime.now()
    )
    
    assert decision.success is False  # Default


@pytest.mark.unit
def test_quality_control_plane_singleton():
    """Test QualityControlPlane is a singleton."""
    cp1 = QualityControlPlane()
    cp2 = QualityControlPlane()
    
    assert cp1 is cp2


@pytest.mark.unit
def test_quality_control_plane_initial_mode():
    """Test QualityControlPlane starts in NORMAL mode."""
    cp = QualityControlPlane()
    
    assert cp.current_mode == SystemMode.NORMAL


@pytest.mark.unit
def test_alert_router_init():
    """Test AlertRouter initialization."""
    router = AlertRouter()
    
    assert router.channels == []
    assert router.alert_history == []


@pytest.mark.unit
def test_quality_state_machine_init():
    """Test QualityStateMachine initialization."""
    sm = QualityStateMachine()
    
    assert hasattr(sm, 'ACTION_MATRIX')
    assert len(sm.ACTION_MATRIX) > 0


@pytest.mark.unit
def test_quality_state_machine_determine_action():
    """Test QualityStateMachine determine_action."""
    sm = QualityStateMachine()
    
    violation = QualityViolation(
        component="test",
        violation_type="test",
        severity="high",
        description="Test",
        timestamp=datetime.now()
    )
    
    action = sm.determine_action(violation)
    
    assert isinstance(action, ActionType)


@pytest.mark.unit
def test_quality_state_machine_should_require_human():
    """Test QualityStateMachine should_require_human."""
    sm = QualityStateMachine()
    
    critical_violation = QualityViolation(
        component="test",
        violation_type="test",
        severity="critical",
        description="Critical issue",
        timestamp=datetime.now()
    )
    
    result = sm.should_require_human(critical_violation, ActionType.ALERT)
    
    assert result is True

"""Tests for policies/__init__.py (backend/quality_control/policies/__init__.py).

Quality Policies - Policy implementations for control plane tests.
"""
import pytest
from datetime import datetime
from unittest.mock import MagicMock, patch

from backend.quality_control.policies import (
    DriftPolicy,
    SLOPolicy,
    AnomalyPolicy,
    PredictionQualityPolicy,
    CompositePolicy,
)
from backend.quality_control.control_plane import QualityViolation, ActionType


@pytest.mark.unit
def test_drift_policy_init():
    """Test DriftPolicy initialization."""
    mock_detector = MagicMock()
    policy = DriftPolicy(prediction_detector=mock_detector)
    
    assert policy.prediction_detector == mock_detector
    assert policy.data_detector is None


@pytest.mark.unit
def test_drift_policy_with_data_detector():
    """Test DriftPolicy with data detector."""
    mock_pred_detector = MagicMock()
    mock_data_detector = MagicMock()
    policy = DriftPolicy(
        prediction_detector=mock_pred_detector,
        data_detector=mock_data_detector
    )
    
    assert policy.data_detector == mock_data_detector


@pytest.mark.unit
def test_drift_policy_no_drift():
    """Test DriftPolicy when no drift detected."""
    mock_detector = MagicMock()
    mock_detector.detect_drift.return_value = None
    
    policy = DriftPolicy(prediction_detector=mock_detector)
    result = policy()
    
    assert result is None
    assert policy.last_check is not None


@pytest.mark.unit
def test_drift_policy_critical_drift():
    """Test DriftPolicy with critical drift."""
    mock_report = MagicMock()
    mock_report.severity = "critical"
    mock_report.drift_type = "prediction"
    mock_report.drift_score = 0.85
    mock_report.recommended_action = "Retrain model"
    mock_report.component = "model_v1"
    mock_report.timestamp = datetime.now()
    mock_report.baseline_stats = {"mean": 0.5}
    mock_report.current_stats = {"mean": 0.8}
    mock_report.window_size = 100
    
    mock_detector = MagicMock()
    mock_detector.detect_drift.return_value = mock_report
    
    policy = DriftPolicy(prediction_detector=mock_detector)
    result = policy()
    
    assert isinstance(result, QualityViolation)
    assert result.severity == "critical"
    assert result.suggested_action == ActionType.ROLLBACK


@pytest.mark.unit
def test_drift_policy_high_drift():
    """Test DriftPolicy with high severity drift."""
    mock_report = MagicMock()
    mock_report.severity = "high"
    mock_report.drift_type = "data"
    mock_report.drift_score = 0.65
    mock_report.recommended_action = "Investigate"
    mock_report.component = "input_pipeline"
    mock_report.timestamp = datetime.now()
    mock_report.baseline_stats = {}
    mock_report.current_stats = {}
    mock_report.window_size = 50
    
    mock_detector = MagicMock()
    mock_detector.detect_drift.return_value = mock_report
    
    policy = DriftPolicy(prediction_detector=mock_detector)
    result = policy()
    
    assert isinstance(result, QualityViolation)
    assert result.severity == "high"
    assert result.suggested_action == ActionType.ALERT


@pytest.mark.unit
def test_slo_policy_init():
    """Test SLOPolicy initialization."""
    mock_tracker = MagicMock()
    policy = SLOPolicy(slo_tracker=mock_tracker)
    
    assert policy.slo_tracker == mock_tracker


@pytest.mark.unit
def test_slo_policy_no_violations():
    """Test SLOPolicy when no SLO violations."""
    mock_tracker = MagicMock()
    mock_tracker.check_all_slos.return_value = []
    
    policy = SLOPolicy(slo_tracker=mock_tracker)
    result = policy()
    
    assert result is None


@pytest.mark.unit
def test_slo_policy_with_violations():
    """Test SLOPolicy with SLO violations."""
    mock_result1 = MagicMock()
    mock_result1.compliant = False
    mock_result1.error_budget_consumed = 0.95
    mock_result1.slo_name = "latency_p95"
    mock_result1.actual = 0.8
    mock_result1.target = 0.5
    mock_result1.timestamp = datetime.now()
    
    mock_tracker = MagicMock()
    mock_tracker.check_all_slos.return_value = [mock_result1]
    
    policy = SLOPolicy(slo_tracker=mock_tracker)
    result = policy()
    
    assert isinstance(result, QualityViolation)
    assert result.severity == "critical"


@pytest.mark.unit
def test_anomaly_policy_init():
    """Test AnomalyPolicy initialization."""
    detectors = {"metric1": MagicMock(), "metric2": MagicMock()}
    policy = AnomalyPolicy(detectors=detectors)
    
    assert policy.detectors == detectors


@pytest.mark.unit
def test_anomaly_policy_no_anomalies():
    """Test AnomalyPolicy when no anomalies detected."""
    mock_detector = MagicMock()
    mock_detector.data_window = [1.0, 2.0, 3.0]
    mock_detector.detect_anomaly.return_value = None
    
    policy = AnomalyPolicy(detectors={"test_metric": mock_detector})
    result = policy()
    
    assert result is None


@pytest.mark.unit
def test_anomaly_policy_with_anomaly():
    """Test AnomalyPolicy with anomaly detected."""
    mock_anomaly = MagicMock()
    mock_anomaly.deviation = 5.0
    mock_anomaly.severity = "high"
    mock_anomaly.anomaly_type = "spike"
    mock_anomaly.current_value = 100.0
    mock_anomaly.expected_range = (50.0, 70.0)
    mock_anomaly.timestamp = datetime.now()
    
    mock_detector = MagicMock()
    mock_detector.data_window = [1.0, 2.0, 100.0]
    mock_detector.detect_anomaly.return_value = mock_anomaly
    
    policy = AnomalyPolicy(detectors={"traffic": mock_detector})
    result = policy()
    
    assert isinstance(result, QualityViolation)
    assert result.severity == "high"


@pytest.mark.unit
def test_prediction_quality_policy_init():
    """Test PredictionQualityPolicy initialization."""
    policy = PredictionQualityPolicy(
        confidence_threshold=0.75,
        calibration_threshold=0.15
    )
    
    assert policy.confidence_threshold == 0.75
    assert policy.calibration_threshold == 0.15


@pytest.mark.unit
def test_prediction_quality_policy_defaults():
    """Test PredictionQualityPolicy default values."""
    policy = PredictionQualityPolicy()
    
    assert policy.confidence_threshold == 0.70
    assert policy.calibration_threshold == 0.10


@pytest.mark.unit
def test_prediction_quality_record_prediction():
    """Test recording prediction."""
    policy = PredictionQualityPolicy()
    
    policy.record_prediction(
        prediction=0.85,
        confidence=0.90,
        actual=0.88
    )
    
    assert len(policy.recent_predictions) == 1
    assert len(policy.recent_confidences) == 1
    assert len(policy.recent_accuracies) == 1


@pytest.mark.unit
def test_prediction_quality_record_many_predictions():
    """Test recording many predictions caps history."""
    policy = PredictionQualityPolicy()
    
    for i in range(1100):
        policy.record_prediction(prediction=0.5, confidence=0.8)
    
    assert len(policy.recent_predictions) <= 1000


@pytest.mark.unit
def test_prediction_quality_low_confidence_rate():
    """Test detection of low confidence rate."""
    policy = PredictionQualityPolicy(confidence_threshold=0.80)
    
    # Record 100 predictions with low confidence
    for i in range(100):
        policy.record_prediction(prediction=0.5, confidence=0.50)
    
    result = policy()
    
    assert isinstance(result, QualityViolation)
    assert result.violation_type == "low_confidence_rate"
    assert result.severity == "high"


@pytest.mark.unit
def test_prediction_quality_calculate_ece():
    """Test Expected Calibration Error calculation."""
    policy = PredictionQualityPolicy()
    
    # Add predictions and accuracies
    for i in range(50):
        policy.record_prediction(prediction=0.8, confidence=0.9, actual=0.85)
    
    ece = policy._calculate_ece()
    
    assert isinstance(ece, float)
    assert ece >= 0


@pytest.mark.unit
def test_prediction_quality_not_enough_data():
    """Test policy returns None when not enough data."""
    policy = PredictionQualityPolicy()
    
    # Only 50 predictions
    for i in range(50):
        policy.record_prediction(prediction=0.5, confidence=0.9)
    
    result = policy()
    
    assert result is None


@pytest.mark.unit
def test_composite_policy_init():
    """Test CompositePolicy initialization."""
    policies = [MagicMock(), MagicMock()]
    composite = CompositePolicy(policies=policies)
    
    assert composite.policies == policies


@pytest.mark.unit
def test_composite_policy_no_violations():
    """Test CompositePolicy when no policies return violations."""
    mock_policy1 = MagicMock()
    mock_policy1.return_value = None
    
    mock_policy2 = MagicMock()
    mock_policy2.return_value = None
    
    composite = CompositePolicy(policies=[mock_policy1, mock_policy2])
    result = composite()
    
    assert result is None


@pytest.mark.unit
def test_composite_policy_returns_most_severe():
    """Test CompositePolicy returns most severe violation."""
    low_violation = QualityViolation(
        component="test",
        violation_type="low",
        severity="low",
        description="Low severity",
        timestamp=datetime.now(),
        suggested_action=ActionType.WARN
    )
    
    critical_violation = QualityViolation(
        component="test",
        violation_type="critical",
        severity="critical",
        description="Critical severity",
        timestamp=datetime.now(),
        suggested_action=ActionType.ROLLBACK
    )
    
    mock_policy1 = MagicMock()
    mock_policy1.return_value = low_violation
    
    mock_policy2 = MagicMock()
    mock_policy2.return_value = critical_violation
    
    composite = CompositePolicy(policies=[mock_policy1, mock_policy2])
    result = composite()
    
    assert result is critical_violation


@pytest.mark.unit
def test_composite_policy_handles_exceptions():
    """Test CompositePolicy handles policy execution exceptions."""
    mock_policy1 = MagicMock()
    mock_policy1.side_effect = Exception("Policy error")
    
    mock_policy2 = MagicMock()
    mock_policy2.return_value = None
    
    composite = CompositePolicy(policies=[mock_policy1, mock_policy2])
    result = composite()
    
    assert result is None


@pytest.mark.unit
def test_drift_policy_medium_drift():
    """Test DriftPolicy with medium severity drift."""
    mock_report = MagicMock()
    mock_report.severity = "medium"
    mock_report.drift_type = "embedding"
    mock_report.drift_score = 0.45
    mock_report.recommended_action = "Monitor"
    mock_report.component = "embeddings"
    mock_report.timestamp = datetime.now()
    mock_report.baseline_stats = {}
    mock_report.current_stats = {}
    mock_report.window_size = 30
    
    mock_detector = MagicMock()
    mock_detector.detect_drift.return_value = mock_report
    
    policy = DriftPolicy(prediction_detector=mock_detector)
    result = policy()
    
    assert isinstance(result, QualityViolation)
    assert result.severity == "medium"
    assert result.suggested_action == ActionType.WARN

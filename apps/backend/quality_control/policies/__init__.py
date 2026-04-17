"""Quality Control Policies for BharatMarket AI.

Implements policy-based quality checks for the control plane.
"""

from typing import Dict, List, Optional, Any, Callable
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum, auto

from backend.quality_control.control_plane import QualityViolation, ActionType


class DriftPolicy:
    """Policy for detecting model/data drift."""
    
    def __init__(self, prediction_detector=None, data_detector=None):
        self.prediction_detector = prediction_detector
        self.data_detector = data_detector
        self.last_check = None
    
    def __call__(self):
        """Execute drift detection."""
        self.last_check = datetime.now()
        
        if self.prediction_detector:
            report = self.prediction_detector.detect_drift()
            if report:
                # Map severity to action
                action_map = {
                    "critical": ActionType.ROLLBACK,
                    "high": ActionType.ALERT,
                    "medium": ActionType.WARN,
                }
                return QualityViolation(
                    component=report.component or "model",
                    violation_type=f"drift_{report.drift_type}",
                    severity=report.severity,
                    description=f"Drift detected: {report.drift_score:.2f}",
                    timestamp=datetime.now(),
                    suggested_action=action_map.get(report.severity, ActionType.WARN),
                )
        return None


class SLOPolicy:
    """Policy for SLO compliance checking."""
    
    def __init__(self, slo_tracker=None):
        self.slo_tracker = slo_tracker
    
    def __call__(self):
        """Execute SLO check."""
        if self.slo_tracker:
            violations = self.slo_tracker.check_all_slos()
            for v in violations:
                if not v.compliant:
                    return QualityViolation(
                        component=v.slo_name,
                        violation_type="slo_violation",
                        severity="critical" if v.error_budget_consumed > 0.9 else "high",
                        description=f"SLO breach: {v.actual:.2f} vs {v.target:.2f}",
                        timestamp=datetime.now(),
                        suggested_action=ActionType.ALERT,
                    )
        return None


class AnomalyPolicy:
    """Policy for anomaly detection."""
    
    def __init__(self, detectors: Dict[str, Any] = None):
        self.detectors = detectors or {}
    
    def __call__(self):
        """Execute anomaly detection."""
        for name, detector in self.detectors.items():
            try:
                if hasattr(detector, 'detect_anomaly'):
                    anomaly = detector.detect_anomaly()
                    if anomaly:
                        return QualityViolation(
                            component=name,
                            violation_type=f"anomaly_{anomaly.anomaly_type}",
                            severity=anomaly.severity,
                            description=f"Anomaly: {anomaly.deviation:.2f} deviation",
                            timestamp=datetime.now(),
                            suggested_action=ActionType.ALERT if anomaly.severity == "high" else ActionType.WARN,
                        )
            except Exception:
                continue
        return None


class PredictionQualityPolicy:
    """Policy for prediction quality monitoring."""
    
    def __init__(self, confidence_threshold: float = 0.70, calibration_threshold: float = 0.10):
        self.confidence_threshold = confidence_threshold
        self.calibration_threshold = calibration_threshold
        self.recent_predictions: List[float] = []
        self.recent_confidences: List[float] = []
        self.recent_accuracies: List[float] = []
        self.max_history = 1000
    
    def record_prediction(self, prediction: float, confidence: float, actual: Optional[float] = None):
        """Record a prediction for quality tracking."""
        self.recent_predictions.append(prediction)
        self.recent_confidences.append(confidence)
        if actual is not None:
            self.recent_accuracies.append(abs(prediction - actual))
        
        # Trim history
        if len(self.recent_predictions) > self.max_history:
            self.recent_predictions = self.recent_predictions[-self.max_history:]
            self.recent_confidences = self.recent_confidences[-self.max_history:]
            self.recent_accuracies = self.recent_accuracies[-self.max_history:]
    
    def _calculate_ece(self) -> float:
        """Calculate Expected Calibration Error."""
        if len(self.recent_accuracies) < 10:
            return 0.0
        # Simplified ECE calculation
        return sum(self.recent_accuracies) / len(self.recent_accuracies)
    
    def __call__(self):
        """Execute quality check."""
        if len(self.recent_predictions) < 100:
            return None
        
        # Check confidence rate
        low_confidence_count = sum(1 for c in self.recent_confidences if c < self.confidence_threshold)
        low_confidence_rate = low_confidence_count / len(self.recent_confidences)
        
        if low_confidence_rate > 0.3:  # 30% threshold
            return QualityViolation(
                component="prediction_quality",
                violation_type="low_confidence_rate",
                severity="high",
                description=f"Low confidence rate: {low_confidence_rate:.1%}",
                timestamp=datetime.now(),
                suggested_action=ActionType.WARN,
            )
        
        return None


class CompositePolicy:
    """Composite policy that aggregates multiple policies."""
    
    def __init__(self, policies: List[Callable] = None):
        self.policies = policies or []
    
    def __call__(self):
        """Execute all policies and return most severe violation."""
        violations = []
        
        for policy in self.policies:
            try:
                result = policy()
                if result:
                    violations.append(result)
            except Exception:
                continue
        
        if not violations:
            return None
        
        # Return most severe
        severity_order = {"critical": 4, "high": 3, "medium": 2, "low": 1}
        return max(violations, key=lambda v: severity_order.get(v.severity, 0))


__all__ = [
    "DriftPolicy",
    "SLOPolicy", 
    "AnomalyPolicy",
    "PredictionQualityPolicy",
    "CompositePolicy",
]

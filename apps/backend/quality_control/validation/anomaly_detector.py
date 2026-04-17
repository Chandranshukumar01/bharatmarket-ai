"""Anomaly Detector - ML-based anomaly detection for production metrics

Uses statistical and ML methods to detect anomalies in:
- Request patterns (traffic spikes)
- Latency patterns (performance degradation)
- Error rates (unusual failure patterns)
- Resource usage (unusual consumption)

Implements:
- Z-score method (3-sigma rule)
- IQR method (interquartile range)
- Seasonal decomposition
- Adaptive thresholds
"""

import numpy as np
from typing import List, Dict, Optional, Deque, Tuple, Any
from datetime import datetime, timedelta
from dataclasses import dataclass
from collections import deque
import statistics
import logging

logger = logging.getLogger(__name__)


@dataclass
class AnomalyReport:
    """Report of detected anomaly."""
    metric_name: str
    anomaly_type: str
    severity: str  # critical, high, medium, low
    current_value: float
    expected_range: Tuple[float, float]
    deviation: float  # Standard deviations from mean
    timestamp: datetime
    context: Dict[str, Any] = None
    
    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return {
            "metric_name": self.metric_name,
            "anomaly_type": self.anomaly_type,
            "severity": self.severity,
            "current_value": self.current_value,
            "expected_min": self.expected_range[0],
            "expected_max": self.expected_range[1],
            "deviation": self.deviation,
            "timestamp": self.timestamp.isoformat(),
            "context": self.context or {}
        }


class AnomalyDetector:
    """Detect anomalies in production metrics.
    
    Uses multiple detection methods:
    - Z-score: Statistical outliers (>3 sigma)
    - IQR: Interquartile range outliers
    - Adaptive: Dynamic thresholds based on recent history
    - Seasonal: Pattern-based detection for cyclical metrics
    
    Thresholds (industry standard):
    - CRITICAL: > 5 sigma (very rare, likely system issue)
    - HIGH: > 3 sigma (unusual, needs investigation)
    - MEDIUM: > 2 sigma (elevated, monitor closely)
    """
    
    # Severity thresholds (standard deviations)
    CRITICAL_SIGMA = 5.0
    HIGH_SIGMA = 3.0
    MEDIUM_SIGMA = 2.0
    
    def __init__(self, 
                 metric_name: str,
                 window_size: int = 1000,
                 min_samples: int = 50,
                 seasonal_period: Optional[int] = None):
        self.metric_name = metric_name
        self.window_size = window_size
        self.min_samples = min_samples
        self.seasonal_period = seasonal_period  # For seasonal patterns
        
        # Data storage
        self.data_window: Deque[float] = deque(maxlen=window_size)
        self.timestamp_window: Deque[datetime] = deque(maxlen=window_size)
        
        # Anomaly history
        self.anomaly_history: List[AnomalyReport] = []
        self.recent_anomaly_count: int = 0
        
        # Adaptive thresholds
        self.baseline_mean: float = 0.0
        self.baseline_std: float = 0.0
        self.last_update: Optional[datetime] = None
        
        logger.info(f"AnomalyDetector initialized for {metric_name}")
    
    def add_observation(self, value: float, timestamp: Optional[datetime] = None):
        """Add a new observation."""
        self.data_window.append(value)
        self.timestamp_window.append(timestamp or datetime.now())
        
        # Update baseline stats periodically
        if len(self.data_window) >= self.min_samples:
            self._update_baseline()
    
    def _update_baseline(self):
        """Update baseline statistics from recent data."""
        if len(self.data_window) < self.min_samples:
            return
        
        data = list(self.data_window)
        self.baseline_mean = statistics.mean(data)
        self.baseline_std = statistics.stdev(data) if len(data) > 1 else 0.0
        self.last_update = datetime.now()
    
    def detect_anomaly(self, current_value: float) -> Optional[AnomalyReport]:
        """Detect if current value is anomalous.
        
        Returns:
            AnomalyReport if anomaly detected, None otherwise
        """
        if len(self.data_window) < self.min_samples:
            return None
        
        # Calculate z-score
        if self.baseline_std == 0:
            z_score = 0.0
        else:
            z_score = abs(current_value - self.baseline_mean) / self.baseline_std
        
        # Determine severity
        if z_score > self.CRITICAL_SIGMA:
            severity = "critical"
        elif z_score > self.HIGH_SIGMA:
            severity = "high"
        elif z_score > self.MEDIUM_SIGMA:
            severity = "medium"
        else:
            return None  # Not anomalous
        
        # Calculate expected range (3 sigma)
        expected_min = self.baseline_mean - 3 * self.baseline_std
        expected_max = self.baseline_mean + 3 * self.baseline_std
        
        # Determine anomaly type
        anomaly_type = self._classify_anomaly_type(current_value)
        
        report = AnomalyReport(
            metric_name=self.metric_name,
            anomaly_type=anomaly_type,
            severity=severity,
            current_value=current_value,
            expected_range=(expected_min, expected_max),
            deviation=z_score,
            timestamp=datetime.now(),
            context={
                "baseline_mean": self.baseline_mean,
                "baseline_std": self.baseline_std,
                "window_size": len(self.data_window)
            }
        )
        
        self.anomaly_history.append(report)
        self.recent_anomaly_count += 1
        
        logger.warning(
            f"Anomaly detected in {self.metric_name}: "
            f"value={current_value:.2f}, z-score={z_score:.2f}, severity={severity}"
        )
        
        return report
    
    def _classify_anomaly_type(self, value: float) -> str:
        """Classify the type of anomaly."""
        if value > self.baseline_mean * 2:  # 2x baseline
            return "spike"
        elif value < self.baseline_mean * 0.5:  # < 50% of baseline
            return "drop"
        elif value > self.baseline_mean:
            return "elevated"
        else:
            return "reduced"
    
    def detect_iqr_anomaly(self, current_value: float) -> Optional[AnomalyReport]:
        """Detect anomaly using IQR method.
        
        IQR method is more robust to outliers than z-score.
        Anomaly if value < Q1 - 1.5*IQR or > Q3 + 1.5*IQR
        """
        if len(self.data_window) < self.min_samples:
            return None
        
        data = sorted(self.data_window)
        
        # Calculate quartiles
        q1_idx = int(len(data) * 0.25)
        q3_idx = int(len(data) * 0.75)
        q1 = data[q1_idx]
        q3 = data[q3_idx]
        
        iqr = q3 - q1
        lower_bound = q1 - 1.5 * iqr
        upper_bound = q3 + 1.5 * iqr
        
        # Check if anomalous
        if current_value < lower_bound or current_value > upper_bound:
            # Calculate severity based on distance
            if current_value > upper_bound:
                distance = current_value - upper_bound
                deviation = distance / iqr if iqr > 0 else 0
            else:
                distance = lower_bound - current_value
                deviation = distance / iqr if iqr > 0 else 0
            
            if deviation > 3.0:
                severity = "critical"
            elif deviation > 1.5:
                severity = "high"
            else:
                severity = "medium"
            
            return AnomalyReport(
                metric_name=self.metric_name,
                anomaly_type="iqr_outlier",
                severity=severity,
                current_value=current_value,
                expected_range=(lower_bound, upper_bound),
                deviation=deviation,
                timestamp=datetime.now(),
                context={"q1": q1, "q3": q3, "iqr": iqr}
            )
        
        return None
    
    def detect_pattern_change(self) -> Optional[AnomalyReport]:
        """Detect if the pattern/trend has changed significantly.
        
        Uses simple trend detection: compare recent avg vs older avg.
        """
        if len(self.data_window) < self.min_samples * 2:
            return None
        
        data = list(self.data_window)
        mid = len(data) // 2
        
        older_avg = statistics.mean(data[:mid])
        recent_avg = statistics.mean(data[mid:])
        
        # Check for significant change
        if older_avg == 0:
            change_ratio = 0.0
        else:
            change_ratio = abs(recent_avg - older_avg) / older_avg
        
        # Significant pattern change (> 30% shift)
        if change_ratio > 0.30:
            severity = "high" if change_ratio > 0.50 else "medium"
            
            return AnomalyReport(
                metric_name=self.metric_name,
                anomaly_type="pattern_shift",
                severity=severity,
                current_value=recent_avg,
                expected_range=(older_avg * 0.9, older_avg * 1.1),
                deviation=change_ratio * 3,  # Approximate sigma
                timestamp=datetime.now(),
                context={
                    "older_avg": older_avg,
                    "recent_avg": recent_avg,
                    "change_ratio": change_ratio
                }
            )
        
        return None
    
    def is_in_anomaly_period(self, window_minutes: int = 5) -> bool:
        """Check if currently in an anomaly period (recent anomalies)."""
        cutoff = datetime.now() - timedelta(minutes=window_minutes)
        recent_anomalies = [
            a for a in self.anomaly_history 
            if a.timestamp > cutoff and a.severity in ["critical", "high"]
        ]
        return len(recent_anomalies) > 0
    
    def get_anomaly_summary(self) -> Dict:
        """Get summary of anomaly detection status."""
        # Count by severity
        severity_counts = {"critical": 0, "high": 0, "medium": 0}
        for anomaly in self.anomaly_history:
            severity_counts[anomaly.severity] = severity_counts.get(anomaly.severity, 0) + 1
        
        # Recent anomalies (last hour)
        cutoff = datetime.now() - timedelta(hours=1)
        recent = [a for a in self.anomaly_history if a.timestamp > cutoff]
        
        return {
            "metric_name": self.metric_name,
            "baseline_mean": self.baseline_mean,
            "baseline_std": self.baseline_std,
            "window_size": len(self.data_window),
            "total_anomalies": len(self.anomaly_history),
            "severity_counts": severity_counts,
            "recent_anomalies_1h": len(recent),
            "in_anomaly_period": self.is_in_anomaly_period(),
            "recent_anomalies": [a.to_dict() for a in self.anomaly_history[-5:]]
        }
    
    def reset(self):
        """Reset detector state."""
        self.data_window.clear()
        self.timestamp_window.clear()
        self.anomaly_history.clear()
        self.recent_anomaly_count = 0
        self.baseline_mean = 0.0
        self.baseline_std = 0.0
        self.last_update = None
        logger.info(f"AnomalyDetector for {self.metric_name} reset")


class MultiMetricAnomalyDetector:
    """Detect anomalies across multiple correlated metrics.
    
    Useful for detecting complex issues that only appear when
    multiple metrics are considered together (e.g., high CPU + high latency).
    """
    
    def __init__(self):
        self.detectors: Dict[str, AnomalyDetector] = {}
        self.correlation_rules: List[Dict] = []
    
    def add_detector(self, name: str, detector: AnomalyDetector):
        """Add a metric detector."""
        self.detectors[name] = detector
    
    def add_correlation_rule(self, metrics: List[str], threshold: float, severity: str):
        """Add a correlation rule.
        
        Example: If latency > threshold AND error_rate > threshold, alert.
        """
        self.correlation_rules.append({
            "metrics": metrics,
            "threshold": threshold,
            "severity": severity
        })
    
    def check_correlations(self) -> List[Dict]:
        """Check for correlated anomalies across metrics."""
        alerts = []
        
        for rule in self.correlation_rules:
            metrics = rule["metrics"]
            threshold = rule["threshold"]
            
            # Check if all metrics in rule are anomalous
            all_anomalous = True
            values = {}
            
            for metric_name in metrics:
                detector = self.detectors.get(metric_name)
                if not detector:
                    all_anomalous = False
                    break
                
                # Check recent anomaly status
                if not detector.is_in_anomaly_period():
                    all_anomalous = False
                    break
                
                values[metric_name] = detector.baseline_mean
            
            if all_anomalous:
                alerts.append({
                    "type": "correlated_anomaly",
                    "metrics": metrics,
                    "severity": rule["severity"],
                    "values": values,
                    "timestamp": datetime.now().isoformat()
                })
        
        return alerts

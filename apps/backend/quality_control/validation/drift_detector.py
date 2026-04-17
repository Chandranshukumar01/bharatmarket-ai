"""Drift Detector - Real-time drift detection for production data

Uses statistical tests (KS test, PSI) to detect distribution drift
in model predictions and input data.
"""

import numpy as np
from typing import List, Dict, Optional, Tuple, Any
from datetime import datetime, timedelta
from dataclasses import dataclass
from collections import deque
import logging

logger = logging.getLogger(__name__)


@dataclass
class DriftReport:
    """Report of detected drift."""
    component: str
    drift_type: str  # concept, data, prediction
    severity: str    # critical, high, medium, low
    drift_score: float
    baseline_stats: Dict[str, float]
    current_stats: Dict[str, float]
    timestamp: datetime
    recommended_action: str
    window_size: int
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "component": self.component,
            "drift_type": self.drift_type,
            "severity": self.severity,
            "drift_score": self.drift_score,
            "baseline_stats": self.baseline_stats,
            "current_stats": self.current_stats,
            "timestamp": self.timestamp.isoformat(),
            "recommended_action": self.recommended_action,
            "window_size": self.window_size
        }


class DriftDetector:
    """Detect drift in production data and predictions.
    
    Uses statistical tests including:
    - Kolmogorov-Smirnov test for distribution comparison
    - Population Stability Index (PSI) for bin-based drift
    - Cosine similarity for embedding drift
    
    Industry thresholds (2026 best practice):
    - SEVERE_DRIFT = 0.30: Critical - retrain immediately
    - MODERATE_DRIFT = 0.10: Warning - increase monitoring
    """
    
    SEVERE_DRIFT = 0.30    # Critical - immediate action required
    MODERATE_DRIFT = 0.10  # Warning - increased monitoring
    
    def __init__(self, 
                 component: str,
                 window_size: int = 1000,
                 min_samples: int = 100,
                 drift_type: str = "prediction"):
        self.component = component
        self.window_size = window_size
        self.min_samples = min_samples
        self.drift_type = drift_type
        
        # Data storage
        self.baseline_data: deque = deque(maxlen=window_size)
        self.current_data: deque = deque(maxlen=window_size)
        self.baseline_embeddings: List[List[float]] = []
        self.current_embeddings: List[List[float]] = []
        
        # Drift history
        self.drift_history: List[DriftReport] = []
        self.last_drift_score: float = 0.0
        
        logger.info(f"DriftDetector initialized for {component} (type: {drift_type})")
    
    def update_baseline(self, data: List[float]):
        """Update baseline distribution with new reference data."""
        self.baseline_data.clear()
        self.baseline_data.extend(data[-self.window_size:])
        logger.info(f"Updated baseline for {self.component}: {len(self.baseline_data)} samples")
    
    def add_observation(self, value: float):
        """Add a current observation."""
        self.current_data.append(value)
        
        # Trim if exceeds window
        while len(self.current_data) > self.window_size:
            self.current_data.popleft()
    
    def add_embedding(self, embedding: List[float]):
        """Add embedding vector for embedding drift detection."""
        self.current_embeddings.append(embedding)
        
        # Keep only window_size recent embeddings
        if len(self.current_embeddings) > self.window_size:
            self.current_embeddings.pop(0)
    
    def detect_drift(self) -> Optional[DriftReport]:
        """Detect if drift has occurred using KS test.
        
        Returns:
            DriftReport if drift detected, None otherwise
        """
        if len(self.baseline_data) < self.min_samples or len(self.current_data) < self.min_samples:
            return None
        
        # Calculate drift score
        drift_score = self._calculate_ks_statistic(
            list(self.baseline_data),
            list(self.current_data)
        )
        
        self.last_drift_score = drift_score
        
        # Calculate statistics
        baseline_stats = {
            "mean": float(np.mean(list(self.baseline_data))),
            "std": float(np.std(list(self.baseline_data))),
            "min": float(np.min(list(self.baseline_data))),
            "max": float(np.max(list(self.baseline_data))),
            "count": len(self.baseline_data)
        }
        
        current_stats = {
            "mean": float(np.mean(list(self.current_data))),
            "std": float(np.std(list(self.current_data))),
            "min": float(np.min(list(self.current_data))),
            "max": float(np.max(list(self.current_data))),
            "count": len(self.current_data)
        }
        
        # Determine severity and action
        if drift_score > self.SEVERE_DRIFT:
            report = DriftReport(
                component=self.component,
                drift_type=self.drift_type,
                severity="critical",
                drift_score=drift_score,
                baseline_stats=baseline_stats,
                current_stats=current_stats,
                timestamp=datetime.now(),
                recommended_action="retrain_model_immediately",
                window_size=len(self.current_data)
            )
            self.drift_history.append(report)
            logger.critical(f"SEVERE DRIFT detected in {self.component}: {drift_score:.3f}")
            return report
        
        elif drift_score > self.MODERATE_DRIFT:
            report = DriftReport(
                component=self.component,
                drift_type=self.drift_type,
                severity="high",
                drift_score=drift_score,
                baseline_stats=baseline_stats,
                current_stats=current_stats,
                timestamp=datetime.now(),
                recommended_action="increase_monitoring_alert_team",
                window_size=len(self.current_data)
            )
            self.drift_history.append(report)
            logger.warning(f"MODERATE DRIFT detected in {self.component}: {drift_score:.3f}")
            return report
        
        # No significant drift
        return None
    
    def detect_embedding_drift(self) -> Optional[DriftReport]:
        """Detect drift in embeddings using cosine similarity.
        
        Returns:
            DriftReport if embedding drift detected
        """
        if len(self.baseline_embeddings) < self.min_samples or len(self.current_embeddings) < self.min_samples:
            return None
        
        # Calculate average cosine similarity
        similarities = []
        for current_emb in self.current_embeddings[-100:]:  # Sample recent
            for baseline_emb in self.baseline_embeddings[-100:]:
                sim = self._cosine_similarity(current_emb, baseline_emb)
                similarities.append(sim)
        
        avg_similarity = np.mean(similarities)
        drift_score = 1.0 - avg_similarity  # Convert to drift score
        
        if drift_score > 0.10:  # 10% embedding drift
            return DriftReport(
                component=self.component,
                drift_type="embedding",
                severity="high" if drift_score > 0.20 else "medium",
                drift_score=drift_score,
                baseline_stats={"avg_similarity": avg_similarity},
                current_stats={"sample_count": len(similarities)},
                timestamp=datetime.now(),
                recommended_action="recompute_embeddings",
                window_size=len(self.current_embeddings)
            )
        
        return None
    
    def _calculate_ks_statistic(self, baseline: List[float], current: List[float]) -> float:
        """Calculate Kolmogorov-Smirnov statistic.
        
        KS test measures the maximum distance between two CDFs.
        Range: 0 (identical) to 1 (completely different)
        """
        try:
            from scipy import stats
            statistic, _ = stats.ks_2samp(baseline, current)
            return float(statistic)
        except ImportError:
            # Fallback if scipy not available
            return self._simple_ks_approximation(baseline, current)
    
    def _simple_ks_approximation(self, baseline: List[float], current: List[float]) -> float:
        """Simplified KS approximation without scipy."""
        baseline_sorted = sorted(baseline)
        current_sorted = sorted(current)
        
        # Simple distance metric between sorted distributions
        n = min(len(baseline_sorted), len(current_sorted))
        max_diff = 0.0
        
        for i in range(n):
            diff = abs(baseline_sorted[i] - current_sorted[i])
            max_diff = max(max_diff, diff)
        
        # Normalize
        baseline_range = max(baseline_sorted) - min(baseline_sorted)
        if baseline_range == 0:
            return 0.0
        
        return min(1.0, max_diff / baseline_range)
    
    def _cosine_similarity(self, a: List[float], b: List[float]) -> float:
        """Calculate cosine similarity between two vectors."""
        dot_product = sum(x * y for x, y in zip(a, b))
        norm_a = np.sqrt(sum(x * x for x in a))
        norm_b = np.sqrt(sum(x * x for x in b))
        
        if norm_a == 0 or norm_b == 0:
            return 0.0
        
        return dot_product / (norm_a * norm_b)
    
    def calculate_psi(self, bins: int = 10) -> float:
        """Calculate Population Stability Index.
        
        PSI is industry standard for measuring distribution shift
        in credit scoring and ML models.
        
        PSI < 0.1: No change
        PSI 0.1-0.25: Moderate change
        PSI > 0.25: Significant change
        """
        if len(self.baseline_data) < self.min_samples or len(self.current_data) < self.min_samples:
            return 0.0
        
        baseline = list(self.baseline_data)
        current = list(self.current_data)
        
        # Create bins based on baseline
        min_val = min(baseline)
        max_val = max(baseline)
        bin_edges = np.linspace(min_val, max_val, bins + 1)
        
        # Calculate bin percentages
        baseline_counts, _ = np.histogram(baseline, bins=bin_edges)
        current_counts, _ = np.histogram(current, bins=bin_edges)
        
        baseline_pct = baseline_counts / len(baseline)
        current_pct = current_counts / len(current)
        
        # Calculate PSI
        psi = 0.0
        for b_pct, c_pct in zip(baseline_pct, current_pct):
            if b_pct > 0 and c_pct > 0:
                psi += (c_pct - b_pct) * np.log(c_pct / b_pct)
        
        return float(psi)
    
    def get_drift_summary(self) -> Dict[str, Any]:
        """Get summary of drift detection status."""
        return {
            "component": self.component,
            "drift_type": self.drift_type,
            "baseline_samples": len(self.baseline_data),
            "current_samples": len(self.current_data),
            "last_drift_score": self.last_drift_score,
            "drift_history_count": len(self.drift_history),
            "recent_drifts": [
                {
                    "timestamp": d.timestamp.isoformat(),
                    "severity": d.severity,
                    "score": d.drift_score
                }
                for d in self.drift_history[-5:]
            ]
        }

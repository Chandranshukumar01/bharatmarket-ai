"""Elite tests for Drift Detector - Real-time drift detection for production data.

Tests for DriftDetector covering:
- Statistical drift detection (KS test approximation)
- PSI (Population Stability Index) calculation
- Embedding drift detection (cosine similarity)
"""

import pytest
import numpy as np
from datetime import datetime
from unittest.mock import patch, MagicMock

@pytest.mark.unit
class TestDriftDetector:
    """Tests for the DriftDetector class."""

    @pytest.mark.unit
    def test_initialization_drift_detector(self):
        from backend.quality_control.validation.drift_detector import DriftDetector
        detector = DriftDetector(component="test_component", window_size=500, min_samples=50, drift_type="feature")
        
        assert detector.component == "test_component"
        assert detector.window_size == 500
        assert detector.min_samples == 50
        assert detector.drift_type == "feature"
        assert len(detector.baseline_data) == 0

    @pytest.mark.unit
    def test_update_baseline(self):
        from backend.quality_control.validation.drift_detector import DriftDetector
        detector = DriftDetector(component="test", window_size=10)
        
        data = [float(i) for i in range(20)]
        detector.update_baseline(data)
        
        # Should only keep the last `window_size` elements
        assert len(detector.baseline_data) == 10
        assert list(detector.baseline_data) == [float(i) for i in range(10, 20)]

    @pytest.mark.unit
    def test_add_observation(self):
        from backend.quality_control.validation.drift_detector import DriftDetector
        detector = DriftDetector(component="test", window_size=5)
        
        for i in range(10):
            detector.add_observation(float(i))
            
        assert len(detector.current_data) == 5
        assert list(detector.current_data) == [5.0, 6.0, 7.0, 8.0, 9.0]

    @pytest.mark.unit
    def test_detect_drift_no_drift(self):
        from backend.quality_control.validation.drift_detector import DriftDetector
        detector = DriftDetector(component="test_model", min_samples=10, window_size=100)
        
        # Identical distributions to guarantee no drift detection via KS test
        baseline = [1.0] * 50
        current = [1.0] * 50
        
        detector.update_baseline(baseline)
        for val in current:
            detector.add_observation(val)
            
        report = detector.detect_drift()
        assert report is None  # Drift score should be small

    @pytest.mark.unit
    def test_detect_drift_severe_drift(self):
        from backend.quality_control.validation.drift_detector import DriftDetector
        detector = DriftDetector(component="test_model", min_samples=10, window_size=100)
        
        # Significantly different distributions to ensure a high KS statistic
        baseline = [1.0] * 50
        current = [100.0] * 50
        
        detector.update_baseline(baseline)
        for val in current:
            detector.add_observation(val)
            
        report = detector.detect_drift()
        assert report is not None
        assert report.severity == "critical"
        assert report.component == "test_model"
        assert report.recommended_action == "retrain_model_immediately"

    @pytest.mark.unit
    def test_detect_drift_moderate_drift(self):
        from backend.quality_control.validation.drift_detector import DriftDetector
        # We need a drift score between 0.10 and 0.30 to trigger moderate drift
        # Hardcode the KS stat function to guarantee this result.
        with patch.object(DriftDetector, '_calculate_ks_statistic', return_value=0.20):
            detector = DriftDetector(component="test_model", min_samples=10, window_size=100)
            detector.update_baseline([1.0] * 20)
            for val in [2.0] * 20:
                detector.add_observation(val)
                
            report = detector.detect_drift()
            
            assert report is not None
            assert report.severity == "high"
            assert report.recommended_action == "increase_monitoring_alert_team"

    @pytest.mark.unit
    def test_calculate_psi(self):
        from backend.quality_control.validation.drift_detector import DriftDetector
        detector = DriftDetector(component="test_model", min_samples=10, window_size=100)
        
        # Reference vs Current for PSI
        baseline = np.random.normal(100, 10, 50).tolist()
        current = np.random.normal(130, 15, 50).tolist()  # shift
        
        detector.update_baseline(baseline)
        for val in current:
            detector.add_observation(val)
            
        psi = detector.calculate_psi(bins=10)
        assert psi > 0.0  # Should be non-zero due to the shift

    @pytest.mark.unit
    def test_embedding_drift(self):
        from backend.quality_control.validation.drift_detector import DriftDetector
        detector = DriftDetector(component="embeddings", min_samples=5, window_size=100)
        
        # Same embeddings = no drift
        for _ in range(10):
            emb = [1.0, 0.0, 0.0]
            detector.baseline_embeddings.append(emb)
            detector.add_embedding(emb)
            
        report = detector.detect_embedding_drift()
        # Cosine similarity is 1.0, drift is 0.0
        assert report is None

        # Different embeddings = drift
        detector.baseline_embeddings.clear()
        detector.current_embeddings.clear()
        
        for _ in range(10):
            detector.baseline_embeddings.append([1.0, 0.0, 0.0])
            detector.add_embedding([0.0, 1.0, 0.0])  # Orthogonal, similarity=0.0
            
        report = detector.detect_embedding_drift()
        assert report is not None
        assert report.drift_type == "embedding"
        assert report.severity == "high"

    @pytest.mark.unit
    def test_get_drift_summary(self):
        from backend.quality_control.validation.drift_detector import DriftDetector
        detector = DriftDetector(component="test_components")
        detector.update_baseline([1.0, 2.0, 3.0])
        detector.add_observation(4.0)
        
        summary = detector.get_drift_summary()
        assert summary["component"] == "test_components"
        assert summary["baseline_samples"] == 3
        assert summary["current_samples"] == 1
        assert "recent_drifts" in summary

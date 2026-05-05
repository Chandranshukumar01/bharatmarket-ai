"""Tests for optimizer failure handling and edge cases.

BEHAVIOR: Failure paths and error handling
ZERO DB - Mock-based isolation
"""

import pytest
from unittest.mock import MagicMock, patch
from apps.backend.infrastructure.analytics.auto_optimizer import (
    CampaignPerformance,
    CampaignPerformanceAnalyzer,
)


class TestTrendCalculationFailures:
    """Trend calculation handles edge cases gracefully"""

    def test_trends_insufficient_data_returns_error(self):
        """
        BEHAVIOR_ID: FAIL_001
        BEHAVIOR: Insufficient data returns error dict, not crash
        """
        analyzer = CampaignPerformanceAnalyzer()
        
        trends = analyzer.calculate_trends([MagicMock()])
        
        assert "error" in trends

    def test_trends_empty_history_returns_error(self):
        """
        BEHAVIOR_ID: FAIL_002
        BEHAVIOR: Empty history returns error
        """
        analyzer = CampaignPerformanceAnalyzer()
        
        trends = analyzer.calculate_trends([])
        
        assert "error" in trends or trends == {}


class TestAnomalyDetectionFailures:
    """Anomaly detection handles edge cases"""

    def test_anomalies_with_stable_history(self):
        """
        BEHAVIOR_ID: FAIL_003
        BEHAVIOR: Stable history with outlier detection
        """
        analyzer = CampaignPerformanceAnalyzer()
        
        history = []
        for i in range(10):
            history.append(
                CampaignPerformance(
                    campaign_id=1,
                    city="mumbai",
                    festival="diwali",
                    business_type="retail",
                    budget=50000,
                    ctr=0.05,
                    conversion_rate=0.02,
                    cost_per_acquisition=200,
                    engagement_score=7.0,
                    roi=2.0,
                    timestamp=MagicMock(),
                )
            )
        
        history.append(
            CampaignPerformance(
                campaign_id=1,
                city="mumbai",
                festival="diwali",
                business_type="retail",
                budget=50000,
                ctr=0.05,
                conversion_rate=0.02,
                cost_per_acquisition=200,
                engagement_score=7.0,
                roi=10.0,  # Outlier
                timestamp=MagicMock(),
            )
        )
        
        anomalies = analyzer.detect_anomalies(history)
        
        assert len(anomalies) > 0
        assert anomalies[0]["severity"] == "high"

    def test_anomalies_with_minimal_history(self):
        """
        BEHAVIOR_ID: FAIL_004
        BEHAVIOR: Minimal history should not crash
        """
        analyzer = CampaignPerformanceAnalyzer()
        
        history = [
            CampaignPerformance(
                campaign_id=1,
                city="mumbai",
                festival="diwali",
                business_type="retail",
                budget=50000,
                ctr=0.05,
                conversion_rate=0.02,
                cost_per_acquisition=200,
                engagement_score=7.0,
                roi=2.0,
                timestamp=MagicMock(),
            )
        ]
        
        anomalies = analyzer.detect_anomalies(history)
        
        assert isinstance(anomalies, list)

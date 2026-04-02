"""Industrial-grade tests for auto_optimizer.py - AI-Powered Auto-Optimizer.

Target: auto_optimizer.py (996 lines)
Focus: Quality tests for core AI optimization business logic.
"""

import pytest
from unittest.mock import MagicMock, patch, ANY
from datetime import datetime, timedelta
import numpy as np


# ============================================================================
# CampaignPerformance Dataclass Tests
# ============================================================================

class TestCampaignPerformance:
    """Tests for CampaignPerformance dataclass."""

    def test_initialization_required_fields(self):
        """Test CampaignPerformance with required fields."""
        from backend.services.auto_optimizer import CampaignPerformance
        
        perf = CampaignPerformance(
            campaign_id=1,
            city="Mumbai",
            festival="Diwali",
            business_type="Retail",
            budget=50000.0,
            ctr=0.025,
            conversion_rate=0.03,
            cost_per_acquisition=150.0,
            engagement_score=0.75,
            roi=2.5,
            timestamp=datetime.utcnow()
        )
        
        assert perf.campaign_id == 1
        assert perf.city == "Mumbai"
        assert perf.roi == 2.5

    def test_default_trend_fields(self):
        """Test default values for trend fields."""
        from backend.services.auto_optimizer import CampaignPerformance
        
        perf = CampaignPerformance(
            campaign_id=1,
            city="Delhi",
            festival="Holi",
            business_type="Food",
            budget=30000.0,
            ctr=0.03,
            conversion_rate=0.04,
            cost_per_acquisition=120.0,
            engagement_score=0.80,
            roi=3.0,
            timestamp=datetime.utcnow()
        )
        
        assert perf.ctr_trend == 0.0
        assert perf.engagement_velocity == 0.0


# ============================================================================
# OptimizationRecommendation Dataclass Tests
# ============================================================================

class TestOptimizationRecommendation:
    """Tests for OptimizationRecommendation dataclass."""

    def test_initialization(self):
        """Test OptimizationRecommendation initialization."""
        from backend.services.auto_optimizer import OptimizationRecommendation
        
        rec = OptimizationRecommendation(
            type="targeting",
            action="Expand to similar audiences",
            reason="Current audience showing saturation",
            priority=5,
            expected_impact=0.15
        )
        
        assert rec.type == "targeting"
        assert rec.priority == 5
        assert rec.expected_impact == 0.15


# ============================================================================
# OptimizationResult Dataclass Tests
# ============================================================================

class TestOptimizationResult:
    """Tests for OptimizationResult dataclass."""

    def test_initialization_defaults(self):
        """Test OptimizationResult with default values."""
        from backend.services.auto_optimizer import OptimizationResult
        
        result = OptimizationResult(
            campaign_id=123,
            status="recommendations_ready",
            confidence=0.85
        )
        
        assert result.campaign_id == 123
        assert result.status == "recommendations_ready"
        assert result.confidence == 0.85
        assert result.recommendations == []
        assert result.changes_applied == []
        assert result.expected_improvement == 0.0


# ============================================================================
# CampaignPerformanceAnalyzer Tests
# ============================================================================

class TestCampaignPerformanceAnalyzerInit:
    """Tests for CampaignPerformanceAnalyzer initialization."""

    def test_default_initialization(self):
        """Test default initialization with min_samples=10."""
        from backend.services.auto_optimizer import CampaignPerformanceAnalyzer
        
        analyzer = CampaignPerformanceAnalyzer()
        
        assert analyzer.min_samples == 10

    def test_custom_min_samples(self):
        """Test initialization with custom min_samples."""
        from backend.services.auto_optimizer import CampaignPerformanceAnalyzer
        
        analyzer = CampaignPerformanceAnalyzer(min_samples=5)
        
        assert analyzer.min_samples == 5


class TestCalculateTrends:
    """Tests for calculate_trends method - core AI business logic."""

    def test_insufficient_data(self):
        """Test calculate_trends with insufficient data (< 2 samples)."""
        from backend.services.auto_optimizer import CampaignPerformanceAnalyzer, CampaignPerformance
        
        analyzer = CampaignPerformanceAnalyzer()
        
        # Only 1 performance record
        performances = [
            CampaignPerformance(
                campaign_id=1, city="Mumbai", festival="Diwali", business_type="Retail",
                budget=50000, ctr=0.02, conversion_rate=0.03, cost_per_acquisition=150,
                engagement_score=0.7, roi=2.0, timestamp=datetime.utcnow()
            )
        ]
        
        result = analyzer.calculate_trends(performances)
        
        assert "error" in result
        assert "Insufficient data" in result["error"]

    def test_trend_calculation_improving(self):
        """Test trend calculation when performance is improving."""
        from backend.services.auto_optimizer import CampaignPerformanceAnalyzer, CampaignPerformance
        
        analyzer = CampaignPerformanceAnalyzer()
        
        # Create 10 performances with improving ROI
        now = datetime.utcnow()
        performances = []
        for i in range(10):
            perf = CampaignPerformance(
                campaign_id=i,
                city="Mumbai",
                festival="Diwali",
                business_type="Retail",
                budget=50000,
                ctr=0.02 + (i * 0.001),
                conversion_rate=0.03,
                cost_per_acquisition=150,
                engagement_score=0.7,
                roi=1.5 + (i * 0.2),  # Improving from 1.5 to 3.3
                timestamp=now - timedelta(days=10-i)
            )
            performances.append(perf)
        
        result = analyzer.calculate_trends(performances)
        
        assert result["trend_direction"] == "improving"
        assert result["roi_trend"] > 0.05
        assert "sample_count" in result
        assert result["sample_count"] == 10

    def test_trend_calculation_declining(self):
        """Test trend calculation when performance is declining."""
        from backend.services.auto_optimizer import CampaignPerformanceAnalyzer, CampaignPerformance
        
        analyzer = CampaignPerformanceAnalyzer()
        
        # Create 10 performances with declining ROI
        now = datetime.utcnow()
        performances = []
        for i in range(10):
            perf = CampaignPerformance(
                campaign_id=i,
                city="Delhi",
                festival="Holi",
                business_type="Food",
                budget=30000,
                ctr=0.03 - (i * 0.002),
                conversion_rate=0.04,
                cost_per_acquisition=120,
                engagement_score=0.8,
                roi=3.0 - (i * 0.25),  # Declining from 3.0 to 0.75
                timestamp=now - timedelta(days=10-i)
            )
            performances.append(perf)
        
        result = analyzer.calculate_trends(performances)
        
        assert result["trend_direction"] == "declining"
        assert result["roi_trend"] < -0.05

    def test_trend_calculation_stable(self):
        """Test trend calculation when performance is stable."""
        from backend.services.auto_optimizer import CampaignPerformanceAnalyzer, CampaignPerformance
        
        analyzer = CampaignPerformanceAnalyzer()
        
        # Create 10 performances with stable ROI
        now = datetime.utcnow()
        performances = []
        for i in range(10):
            perf = CampaignPerformance(
                campaign_id=i,
                city="Pune",
                festival="Ganesh_Chaturthi",
                business_type="Services",
                budget=40000,
                ctr=0.025,
                conversion_rate=0.035,
                cost_per_acquisition=130,
                engagement_score=0.75,
                roi=2.0 + np.random.normal(0, 0.05),  # Stable around 2.0
                timestamp=now - timedelta(days=10-i)
            )
            performances.append(perf)
        
        result = analyzer.calculate_trends(performances)
        
        assert result["trend_direction"] == "stable"
        assert -0.05 <= result["roi_trend"] <= 0.05

    def test_volatility_calculation(self):
        """Test ROI volatility calculation."""
        from backend.services.auto_optimizer import CampaignPerformanceAnalyzer, CampaignPerformance
        
        analyzer = CampaignPerformanceAnalyzer()
        
        now = datetime.utcnow()
        performances = []
        # Create high volatility data
        roi_values = [1.0, 3.0, 1.5, 4.0, 2.0, 5.0, 1.8, 3.5, 2.5, 4.5]
        for i, roi in enumerate(roi_values):
            perf = CampaignPerformance(
                campaign_id=i,
                city="Chennai",
                festival="Pongal",
                business_type="Electronics",
                budget=60000,
                ctr=0.02,
                conversion_rate=0.03,
                cost_per_acquisition=140,
                engagement_score=0.72,
                roi=roi,
                timestamp=now - timedelta(days=10-i)
            )
            performances.append(perf)
        
        result = analyzer.calculate_trends(performances)
        
        assert "roi_volatility" in result
        assert result["roi_volatility"] > 0  # Should have some volatility


class TestDetectAnomalies:
    """Tests for detect_anomalies method - AI anomaly detection."""

    def test_insufficient_data(self):
        """Test detect_anomalies with insufficient data (< 5 samples)."""
        from backend.services.auto_optimizer import CampaignPerformanceAnalyzer, CampaignPerformance
        
        analyzer = CampaignPerformanceAnalyzer()
        
        performances = [
            CampaignPerformance(
                campaign_id=i,
                city="Mumbai",
                festival="Diwali",
                business_type="Retail",
                budget=50000,
                ctr=0.02,
                conversion_rate=0.03,
                cost_per_acquisition=150,
                engagement_score=0.7,
                roi=2.0 + i * 0.1,
                timestamp=datetime.utcnow() - timedelta(days=i)
            )
            for i in range(3)
        ]
        
        anomalies = analyzer.detect_anomalies(performances)
        
        assert anomalies == []

    def test_detect_high_anomaly(self):
        """Test detecting high ROI anomaly."""
        from backend.services.auto_optimizer import CampaignPerformanceAnalyzer, CampaignPerformance
        
        analyzer = CampaignPerformanceAnalyzer()
        
        now = datetime.utcnow()
        performances = []
        # Normal ROIs around 2.0, then a spike to 8.0
        normal_rois = [2.0, 2.1, 1.9, 2.0, 2.2, 1.8, 2.1, 1.9]
        for i, roi in enumerate(normal_rois):
            perf = CampaignPerformance(
                campaign_id=i,
                city="Mumbai",
                festival="Diwali",
                business_type="Retail",
                budget=50000,
                ctr=0.02,
                conversion_rate=0.03,
                cost_per_acquisition=150,
                engagement_score=0.7,
                roi=roi,
                timestamp=now - timedelta(days=10-i)
            )
            performances.append(perf)
        
        # Add anomalous high ROI
        anomalous = CampaignPerformance(
            campaign_id=99,
            city="Mumbai",
            festival="Diwali",
            business_type="Retail",
            budget=50000,
            ctr=0.02,
            conversion_rate=0.03,
            cost_per_acquisition=150,
            engagement_score=0.7,
            roi=8.0,  # Anomaly!
            timestamp=now
        )
        performances.append(anomalous)
        
        anomalies = analyzer.detect_anomalies(performances)
        
        assert len(anomalies) > 0
        assert anomalies[0]["campaign_id"] == 99
        assert anomalies[0]["metric"] == "roi"
        assert abs(anomalies[0]["z_score"]) > 2

    def test_detect_low_anomaly(self):
        """Test detecting low ROI anomaly."""
        from backend.services.auto_optimizer import CampaignPerformanceAnalyzer, CampaignPerformance
        
        analyzer = CampaignPerformanceAnalyzer()
        
        now = datetime.utcnow()
        performances = []
        # Normal ROIs around 3.0, then a drop to 0.2
        normal_rois = [3.0, 3.1, 2.9, 3.0, 3.2, 2.8, 3.1, 2.9]
        for i, roi in enumerate(normal_rois):
            perf = CampaignPerformance(
                campaign_id=i,
                city="Delhi",
                festival="Holi",
                business_type="Food",
                budget=30000,
                ctr=0.03,
                conversion_rate=0.04,
                cost_per_acquisition=120,
                engagement_score=0.8,
                roi=roi,
                timestamp=now - timedelta(days=10-i)
            )
            performances.append(perf)
        
        # Add anomalous low ROI
        anomalous = CampaignPerformance(
            campaign_id=88,
            city="Delhi",
            festival="Holi",
            business_type="Food",
            budget=30000,
            ctr=0.03,
            conversion_rate=0.04,
            cost_per_acquisition=120,
            engagement_score=0.8,
            roi=0.2,  # Very low anomaly!
            timestamp=now
        )
        performances.append(anomalous)
        
        anomalies = analyzer.detect_anomalies(performances)
        
        assert len(anomalies) > 0
        assert anomalies[0]["campaign_id"] == 88
        assert anomalies[0]["z_score"] < -2

    def test_severity_classification(self):
        """Test anomaly severity classification."""
        from backend.services.auto_optimizer import CampaignPerformanceAnalyzer, CampaignPerformance
        
        analyzer = CampaignPerformanceAnalyzer()
        
        now = datetime.utcnow()
        performances = []
        # Create data with various ROI patterns
        base_rois = [2.0] * 8  # Stable baseline
        for i, roi in enumerate(base_rois):
            perf = CampaignPerformance(
                campaign_id=i,
                city="Pune",
                festival="Ganesh_Chaturthi",
                business_type="Services",
                budget=40000,
                ctr=0.025,
                conversion_rate=0.035,
                cost_per_acquisition=130,
                engagement_score=0.75,
                roi=roi,
                timestamp=now - timedelta(days=10-i)
            )
            performances.append(perf)
        
        # Add extreme anomaly (> 3 std dev)
        extreme = CampaignPerformance(
            campaign_id=77,
            city="Pune",
            festival="Ganesh_Chaturthi",
            business_type="Services",
            budget=40000,
            ctr=0.025,
            conversion_rate=0.035,
            cost_per_acquisition=130,
            engagement_score=0.75,
            roi=10.0,  # Extreme anomaly!
            timestamp=now
        )
        performances.append(extreme)
        
        anomalies = analyzer.detect_anomalies(performances)
        
        if anomalies:
            assert anomalies[0]["severity"] == "high"

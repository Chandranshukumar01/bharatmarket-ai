"""Tests for Campaign Performance Analyzer and AutoOptimizer.

Unit tests for backend/domain/campaign/optimizer.py
"""
import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, AsyncMock, MagicMock

import numpy as np

from backend.domain.campaign.optimizer import (
    CampaignPerformance,
    CampaignPerformanceAnalyzer,
    OptimizationRecommendation,
    OptimizationResult,
    AutoOptimizer
)


@pytest.fixture
def sample_performances():
    """Create sample campaign performance data."""
    base_time = datetime.now()
    performances = []
    
    for i in range(20):
        performances.append(CampaignPerformance(
            campaign_id=1,
            city="jaipur",
            festival="diwali",
            business_type="jewelry",
            budget=25000.0,
            ctr=0.05 + (i * 0.001),  # Increasing CTR
            conversion_rate=0.03,
            cost_per_acquisition=80.0,
            engagement_score=0.6,
            roi=1.5 + (i * 0.05),  # Improving ROI
            timestamp=base_time - timedelta(days=20-i)
        ))
    
    return performances


@pytest.fixture
def declining_performances():
    """Create sample with declining performance."""
    base_time = datetime.now()
    performances = []
    
    for i in range(20):
        performances.append(CampaignPerformance(
            campaign_id=1,
            city="jaipur",
            festival="diwali",
            business_type="jewelry",
            budget=25000.0,
            ctr=0.08 - (i * 0.002),  # Declining CTR
            conversion_rate=0.02,
            cost_per_acquisition=120.0,
            engagement_score=0.4,
            roi=2.0 - (i * 0.08),  # Declining ROI
            timestamp=base_time - timedelta(days=20-i)
        ))
    
    return performances


class TestCampaignPerformance:
    """Test CampaignPerformance dataclass."""
    
    def test_creation(self):
        """Test CampaignPerformance creation with all fields."""
        perf = CampaignPerformance(
            campaign_id=1,
            city="mumbai",
            festival="ganesh_chaturthi",
            business_type="retail",
            budget=50000.0,
            ctr=0.05,
            conversion_rate=0.03,
            cost_per_acquisition=100.0,
            engagement_score=0.7,
            roi=2.0,
            timestamp=datetime.now()
        )
        
        assert perf.campaign_id == 1
        assert perf.city == "mumbai"
        assert perf.roi == 2.0


class TestCampaignPerformanceAnalyzer:
    """Test CampaignPerformanceAnalyzer class."""
    
    def test_calculate_trends_insufficient_data(self):
        """Test trend calculation with insufficient data."""
        analyzer = CampaignPerformanceAnalyzer(min_samples=10)
        
        # Only 1 performance entry
        single_perf = [CampaignPerformance(
            campaign_id=1, city="test", festival="test", 
            business_type="test", budget=1000.0,
            ctr=0.05, conversion_rate=0.03, cost_per_acquisition=100.0,
            engagement_score=0.6, roi=1.5, timestamp=datetime.now()
        )]
        
        trends = analyzer.calculate_trends(single_perf)
        assert "error" in trends
    
    def test_calculate_trends_improving(self, sample_performances):
        """Test trend calculation with improving performance."""
        analyzer = CampaignPerformanceAnalyzer()
        
        trends = analyzer.calculate_trends(sample_performances)
        
        assert trends["trend_direction"] == "improving"
        assert trends["roi_trend"] > 0
        assert trends["sample_count"] == 20
    
    def test_calculate_trends_declining(self, declining_performances):
        """Test trend calculation with declining performance."""
        analyzer = CampaignPerformanceAnalyzer()
        
        trends = analyzer.calculate_trends(declining_performances)
        
        assert trends["trend_direction"] == "declining"
        assert trends["roi_trend"] < 0
    
    def test_detect_anomalies_insufficient_data(self):
        """Test anomaly detection with insufficient data."""
        analyzer = CampaignPerformanceAnalyzer()
        
        single_perf = [CampaignPerformance(
            campaign_id=1, city="test", festival="test",
            business_type="test", budget=1000.0,
            ctr=0.05, conversion_rate=0.03, cost_per_acquisition=100.0,
            engagement_score=0.6, roi=1.5, timestamp=datetime.now()
        )]
        
        anomalies = analyzer.detect_anomalies(single_perf)
        assert anomalies == []
    
    def test_detect_anomalies_with_outliers(self, sample_performances):
        """Test anomaly detection with outliers."""
        analyzer = CampaignPerformanceAnalyzer()
        
        # Add an outlier
        outlier = CampaignPerformance(
            campaign_id=1, city="test", festival="test",
            business_type="test", budget=1000.0,
            ctr=0.05, conversion_rate=0.03, cost_per_acquisition=100.0,
            engagement_score=0.6, roi=10.0,  # Extreme outlier
            timestamp=datetime.now()
        )
        sample_performances.append(outlier)
        
        anomalies = analyzer.detect_anomalies(sample_performances)
        
        assert len(anomalies) > 0
        assert anomalies[0]["metric"] == "roi"


class TestAutoOptimizer:
    """Test AutoOptimizer class."""
    
    def test_init_defaults(self):
        """Test initialization with default values."""
        optimizer = AutoOptimizer()
        
        assert optimizer.min_samples == 10
        assert optimizer.auto_optimize_threshold == 0.8
        assert optimizer.optimization_interval == 3600
        assert optimizer.running is False
    
    def test_init_custom_values(self):
        """Test initialization with custom values."""
        optimizer = AutoOptimizer(
            min_samples=20,
            auto_optimize_threshold=0.9,
            optimization_interval=1800
        )
        
        assert optimizer.min_samples == 20
        assert optimizer.auto_optimize_threshold == 0.9
        assert optimizer.optimization_interval == 1800
    
    @pytest.mark.asyncio
    async def test_start_stop(self):
        """Test starting and stopping the optimizer."""
        optimizer = AutoOptimizer(optimization_interval=0.1)
        
        # Start
        await optimizer.start()
        assert optimizer.running is True
        assert optimizer._task is not None
        
        # Stop
        await optimizer.stop()
        assert optimizer.running is False
    
    @pytest.mark.asyncio
    async def test_reset_state(self):
        """Test reset_state clears history."""
        optimizer = AutoOptimizer()
        
        # Add some history
        optimizer.optimization_history.append({"test": "data"})
        optimizer.running = True
        
        # Reset
        optimizer.reset_state()
        
        assert len(optimizer.optimization_history) == 0
        assert optimizer.running is False
    
    def test_get_optimization_history_empty(self):
        """Test getting history when empty."""
        optimizer = AutoOptimizer()
        
        history = optimizer.get_optimization_history()
        assert history == []
    
    def test_get_optimization_history_with_data(self):
        """Test getting history with data."""
        optimizer = AutoOptimizer()
        
        # Add history entries
        for i in range(5):
            optimizer.optimization_history.append({
                "campaign_id": i,
                "timestamp": datetime.now().isoformat()
            })
        
        history = optimizer.get_optimization_history()
        assert len(history) == 5
        
        # Filter by campaign_id
        filtered = optimizer.get_optimization_history(campaign_id=2)
        assert len(filtered) == 1
        assert filtered[0]["campaign_id"] == 2
    
    def test_get_optimization_history_limit(self):
        """Test history limit parameter."""
        optimizer = AutoOptimizer()
        
        # Add 100 entries
        for i in range(100):
            optimizer.optimization_history.append({"index": i})
        
        history = optimizer.get_optimization_history(limit=10)
        assert len(history) == 10
        assert history[0]["index"] == 90  # Last 10 entries


class TestOptimizationRecommendations:
    """Test recommendation generation logic."""
    
    def test_recommendation_creation(self):
        """Test OptimizationRecommendation dataclass."""
        rec = OptimizationRecommendation(
            type="targeting",
            action="expand_audience",
            reason="CTR declining",
            priority=5,
            expected_impact=0.15
        )
        
        assert rec.type == "targeting"
        assert rec.priority == 5
        assert rec.expected_impact == 0.15
    
    def test_recommendations_sorted_by_priority(self):
        """Test that recommendations are sorted by priority."""
        optimizer = AutoOptimizer()
        
        trends = {
            "ctr_trend": -0.20,  # Significant decline
            "roi_trend": -0.10,
            "trend_direction": "declining"
        }
        
        latest = CampaignPerformance(
            campaign_id=1, city="test", festival="test",
            business_type="test", budget=1000.0,
            ctr=0.02, conversion_rate=0.01, cost_per_acquisition=150.0,
            engagement_score=0.2, roi=0.5, timestamp=datetime.now()
        )
        
        recommendations = optimizer._generate_recommendations(
            campaign_id=1,
            trends=trends,
            latest=latest,
            anomalies=[]
        )
        
        # Should have multiple recommendations
        assert len(recommendations) > 0
        
        # Should be sorted by priority descending
        priorities = [r.priority for r in recommendations]
        assert priorities == sorted(priorities, reverse=True)
    
    def test_recommendation_ctr_declining_significant(self):
        """Test recommendation for significant CTR decline."""
        optimizer = AutoOptimizer()
        
        trends = {"ctr_trend": -0.20}  # 20% decline
        latest = CampaignPerformance(
            campaign_id=1, city="test", festival="test",
            business_type="test", budget=1000.0,
            ctr=0.03, conversion_rate=0.02, cost_per_acquisition=100.0,
            engagement_score=0.5, roi=1.0, timestamp=datetime.now()
        )
        
        recommendations = optimizer._generate_recommendations(
            1, trends, latest, []
        )
        
        targeting_recs = [r for r in recommendations if r.type == "targeting"]
        assert len(targeting_recs) > 0
        assert targeting_recs[0].priority == 5
    
    def test_recommendation_high_engagement_low_conversion(self):
        """Test recommendation for high engagement but low conversion."""
        optimizer = AutoOptimizer()
        
        trends = {}
        latest = CampaignPerformance(
            campaign_id=1, city="test", festival="test",
            business_type="test", budget=1000.0,
            ctr=0.08, conversion_rate=0.01,  # High engagement, low conversion
            cost_per_acquisition=100.0,
            engagement_score=0.75,  # > 70%
            roi=1.0, timestamp=datetime.now()
        )
        
        recommendations = optimizer._generate_recommendations(
            1, trends, latest, []
        )
        
        creative_recs = [r for r in recommendations if r.type == "creative"]
        assert len(creative_recs) > 0


class TestConfidenceCalculation:
    """Test confidence score calculation."""
    
    def test_confidence_with_many_samples(self):
        """Test higher confidence with more samples."""
        optimizer = AutoOptimizer()
        
        recommendations = [
            OptimizationRecommendation("test", "test", "test", 4, 0.1)
        ]
        trends = {"trend_direction": "stable"}
        
        # With 50+ samples
        confidence_50 = optimizer._calculate_confidence(
            recommendations, trends, 50
        )
        
        # With 10 samples
        confidence_10 = optimizer._calculate_confidence(
            recommendations, trends, 10
        )
        
        assert confidence_50 > confidence_10
    
    def test_confidence_with_declining_trend(self):
        """Test higher confidence with clear declining trend."""
        optimizer = AutoOptimizer()
        
        recommendations = []
        
        declining_trend = {"trend_direction": "declining"}
        stable_trend = {"trend_direction": "stable"}
        
        confidence_declining = optimizer._calculate_confidence(
            recommendations, declining_trend, 20
        )
        confidence_stable = optimizer._calculate_confidence(
            recommendations, stable_trend, 20
        )
        
        assert confidence_declining > confidence_stable
    
    def test_confidence_with_high_priority_recommendations(self):
        """Test higher confidence with high priority recommendations."""
        optimizer = AutoOptimizer()
        
        high_priority = [
            OptimizationRecommendation("test", "test", "test", 5, 0.1)
        ]
        low_priority = [
            OptimizationRecommendation("test", "test", "test", 2, 0.1)
        ]
        trends = {}
        
        confidence_high = optimizer._calculate_confidence(
            high_priority, trends, 20
        )
        confidence_low = optimizer._calculate_confidence(
            low_priority, trends, 20
        )
        
        assert confidence_high > confidence_low
    
    def test_confidence_capped_at_95(self):
        """Test confidence is capped at 0.95."""
        optimizer = AutoOptimizer()
        
        recommendations = [
            OptimizationRecommendation("test", "test", "test", 5, 0.1)
        ]
        trends = {"trend_direction": "declining"}
        
        confidence = optimizer._calculate_confidence(
            recommendations, trends, 100
        )
        
        assert confidence <= 0.95


class TestOptimizationResult:
    """Test OptimizationResult dataclass."""
    
    def test_result_creation_auto_optimized(self):
        """Test creating auto-optimized result."""
        result = OptimizationResult(
            campaign_id=1,
            status="auto_optimized",
            confidence=0.85,
            recommendations=[],
            changes_applied=[{"change": "test"}],
            expected_improvement=0.15
        )
        
        assert result.status == "auto_optimized"
        assert result.confidence == 0.85
        assert len(result.changes_applied) == 1
    
    def test_result_creation_insufficient_data(self):
        """Test creating insufficient data result."""
        result = OptimizationResult(
            campaign_id=1,
            status="insufficient_data",
            confidence=0.0,
            recommendations=[],
            changes_applied=[],
            expected_improvement=0.0
        )
        
        assert result.status == "insufficient_data"
        assert result.confidence == 0.0


@pytest.mark.asyncio
class TestAutoOptimizerAsync:
    """Async tests for AutoOptimizer."""
    
    async def test_analyze_and_optimize_insufficient_data(self):
        """Test analysis with insufficient data returns correct status."""
        optimizer = AutoOptimizer(min_samples=10)
        
        with patch.object(optimizer, '_fetch_performance', return_value=[]):
            result = await optimizer.analyze_and_optimize(1)
        
        assert result.status == "insufficient_data"
        assert result.confidence == 0.0
    
    async def test_analyze_and_optimize_with_data(self, sample_performances):
        """Test analysis with sufficient data."""
        optimizer = AutoOptimizer(min_samples=5)
        
        with patch.object(optimizer, '_fetch_performance', return_value=sample_performances):
            result = await optimizer.analyze_and_optimize(1)
        
        assert result.campaign_id == 1
        assert result.confidence > 0
        assert len(result.recommendations) >= 0
    
    async def test_apply_optimizations_skips_alerts(self):
        """Test that alert recommendations are not auto-applied."""
        optimizer = AutoOptimizer()
        
        recommendations = [
            OptimizationRecommendation("alert", "pause_and_review", "High risk", 5, 0.0),
            OptimizationRecommendation("targeting", "expand", "Low CTR", 4, 0.1)
        ]
        
        with patch.object(optimizer, '_execute_change', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = {"status": "applied"}
            
            changes = await optimizer._apply_optimizations(1, recommendations)
            
            # Should only call execute for non-alert recommendations
            assert mock_execute.call_count == 1


class TestCampaignPerformanceIntegration:
    """Integration-style tests for campaign performance analysis."""
    
    def test_full_analysis_workflow(self, sample_performances, declining_performances):
        """Test complete analysis workflow from data to recommendations."""
        analyzer = CampaignPerformanceAnalyzer()
        optimizer = AutoOptimizer(min_samples=5)
        
        # Analyze improving campaign
        trends = analyzer.calculate_trends(sample_performances)
        anomalies = analyzer.detect_anomalies(sample_performances)
        
        latest = sample_performances[-1]
        recommendations = optimizer._generate_recommendations(
            1, trends, latest, anomalies
        )
        
        confidence = optimizer._calculate_confidence(
            recommendations, trends, len(sample_performances)
        )
        
        # Improving campaign should have recommendations but maybe not auto-optimize
        assert confidence > 0.5
        
        # Analyze declining campaign
        trends_declining = analyzer.calculate_trends(declining_performances)
        latest_declining = declining_performances[-1]
        recommendations_declining = optimizer._generate_recommendations(
            1, trends_declining, latest_declining, []
        )
        
        # Declining campaign should have more/higher priority recommendations
        assert len(recommendations_declining) >= len(recommendations)

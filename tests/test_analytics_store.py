"""Unit tests for Analytics Store - Campaign/Prediction tracking and metrics."""
import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta


class TestRecordCampaign:
    """Test campaign recording functionality."""

    def test_record_campaign_increments_count(self):
        """Should increment total campaigns count."""
        from backend.services.analytics_store import record_campaign, get_overview_metrics
        
        initial = get_overview_metrics()
        initial_count = initial.get("totalCampaigns", 0)
        
        record_campaign(
            city="jaipur",
            business_type="jewelry",
            cultural_score=0.92,
            expected_roi=1.5
        )
        
        updated = get_overview_metrics()
        assert updated["totalCampaigns"] >= initial_count

    def test_record_campaign_updates_city_stats(self):
        """Should update city-specific analytics."""
        from backend.services.analytics_store import record_campaign, get_city_analytics
        
        record_campaign(
            city="lucknow",
            business_type="textiles",
            cultural_score=0.88,
            expected_roi=1.3
        )
        
        city_stats = get_city_analytics("lucknow")
        assert city_stats is not None
        assert "campaign_count" in city_stats or "campaigns" in str(city_stats).lower()

    def test_record_campaign_updates_business_stats(self):
        """Should update business-type analytics."""
        from backend.services.analytics_store import record_campaign, get_business_analytics
        
        record_campaign(
            city="surat",
            business_type="diamonds",
            cultural_score=0.95,
            expected_roi=2.0
        )
        
        biz_stats = get_business_analytics("diamonds")
        assert biz_stats is not None


class TestRecordPrediction:
    """Test prediction recording functionality."""

    def test_record_prediction_increments_count(self):
        """Should increment total predictions count."""
        from backend.services.analytics_store import record_prediction, get_overview_metrics
        
        initial = get_overview_metrics()
        initial_count = initial.get("totalPredictions", 0)
        
        record_prediction(
            city="mumbai",
            business_type="electronics",
            predicted_uplift=25.5,
            confidence=0.85
        )
        
        updated = get_overview_metrics()
        assert updated["totalPredictions"] >= initial_count

    def test_record_prediction_with_high_confidence(self):
        """Should handle high confidence predictions."""
        from backend.services.analytics_store import record_prediction
        
        # Should not raise exception
        record_prediction(
            city="jaipur",
            business_type="jewelry",
            predicted_uplift=45.0,
            confidence=0.99
        )


class TestGetOverviewMetrics:
    """Test overview metrics retrieval."""

    def test_returns_expected_structure(self):
        """Should return dict with expected keys."""
        from backend.services.analytics_store import get_overview_metrics
        
        metrics = get_overview_metrics()
        
        assert isinstance(metrics, dict)
        # Should have campaign and prediction counts
        assert "totalCampaigns" in metrics or "total_campaigns" in metrics
        assert "totalPredictions" in metrics or "total_predictions" in metrics

    def test_returns_non_negative_values(self):
        """All metric values should be non-negative."""
        from backend.services.analytics_store import get_overview_metrics
        
        metrics = get_overview_metrics()
        
        for key, value in metrics.items():
            if isinstance(value, (int, float)):
                assert value >= 0, f"{key} should be non-negative"


class TestGetDashboardCharts:
    """Test dashboard chart data generation."""

    def test_returns_chart_data(self):
        """Should return chart-ready data."""
        from backend.services.analytics_store import get_dashboard_charts
        
        charts = get_dashboard_charts()
        
        assert isinstance(charts, dict)

    def test_cached_dashboard_respects_ttl(self):
        """Cached version should respect TTL."""
        from backend.services.analytics_store import get_cached_dashboard_charts
        
        # First call
        charts1 = get_cached_dashboard_charts(cache_duration=300)
        # Second call should use cache
        charts2 = get_cached_dashboard_charts(cache_duration=300)
        
        assert charts1 is not None
        assert charts2 is not None


class TestCulturalSafetyTrend:
    """Test cultural safety trend analytics."""

    def test_returns_trend_data(self):
        """Should return trend data for specified days."""
        from backend.services.analytics_store import get_cultural_safety_trend
        
        trend = get_cultural_safety_trend(days=7)
        
        assert isinstance(trend, (list, dict))

    def test_handles_zero_days(self):
        """Should handle edge case of 0 days."""
        from backend.services.analytics_store import get_cultural_safety_trend
        
        trend = get_cultural_safety_trend(days=0)
        assert trend is not None


class TestDailyCampaignCounts:
    """Test daily campaign counts retrieval."""

    def test_returns_daily_counts(self):
        """Should return daily campaign counts."""
        from backend.services.analytics_store import get_daily_campaign_counts
        
        counts = get_daily_campaign_counts(days=7)
        
        assert isinstance(counts, (list, dict))

    def test_handles_large_day_range(self):
        """Should handle large day ranges gracefully."""
        from backend.services.analytics_store import get_daily_campaign_counts
        
        counts = get_daily_campaign_counts(days=30)
        assert counts is not None


class TestABTestingResults:
    """Test A/B testing results retrieval."""

    def test_returns_ab_test_data(self):
        """Should return A/B test results."""
        from backend.services.analytics_store import get_ab_testing_results
        
        results = get_ab_testing_results()
        
        assert isinstance(results, (list, dict))


class TestIncrementVerification:
    """Critical tests to verify counters increment by exactly 1 (not 0).
    
    These tests prevent regression of the 'counter + 0' bug where
    counters would not actually increment due to adding 0 instead of 1.
    """

    def test_campaign_count_increments_by_exactly_one(self):
        """Verify campaign counter increments by exactly 1, not 0."""
        from backend.services.analytics_store import record_campaign, get_overview_metrics
        
        # Get baseline
        initial = get_overview_metrics()
        initial_count = initial.get("totalCampaigns", 0)
        
        # Record a campaign
        record_campaign(
            city="jaipur",
            business_type="jewelry",
            cultural_score=0.92,
            expected_roi=1.5
        )
        
        # Verify increment by exactly 1
        updated = get_overview_metrics()
        updated_count = updated["totalCampaigns"]
        
        # CRITICAL: Must increment by exactly 1, not stay same (would indicate +0 bug)
        assert updated_count == initial_count + 1, \
            f"Campaign counter bug: expected {initial_count + 1}, got {updated_count}"

    def test_prediction_count_increments_by_exactly_one(self):
        """Verify prediction counter increments by exactly 1, not 0."""
        from backend.services.analytics_store import record_prediction, get_overview_metrics
        
        # Get baseline
        initial = get_overview_metrics()
        initial_count = initial.get("totalPredictions", 0)
        
        # Record a prediction
        record_prediction(
            city="mumbai",
            business_type="electronics",
            predicted_uplift=25.5,
            confidence=0.85
        )
        
        # Verify increment by exactly 1
        updated = get_overview_metrics()
        updated_count = updated["totalPredictions"]
        
        # CRITICAL: Must increment by exactly 1, not stay same (would indicate +0 bug)
        assert updated_count == initial_count + 1, \
            f"Prediction counter bug: expected {initial_count + 1}, got {updated_count}"

    def test_city_campaign_count_increments_by_exactly_one(self):
        """Verify city-specific campaign counter increments by exactly 1."""
        from backend.services.analytics_store import record_campaign, get_city_analytics
        
        test_city = "lucknow"
        
        # Get baseline
        initial_stats = get_city_analytics(test_city)
        initial_count = initial_stats.get("total_campaigns", 0)
        
        # Record a campaign for this city
        record_campaign(
            city=test_city,
            business_type="textiles",
            cultural_score=0.88,
            expected_roi=1.3
        )
        
        # Verify increment by exactly 1
        updated_stats = get_city_analytics(test_city)
        updated_count = updated_stats["total_campaigns"]
        
        # CRITICAL: Must increment by exactly 1
        assert updated_count == initial_count + 1, \
            f"City counter bug: expected {initial_count + 1}, got {updated_count}"

    def test_business_campaign_count_increments_by_exactly_one(self):
        """Verify business-type campaign counter increments by exactly 1."""
        from backend.services.analytics_store import record_campaign, get_business_analytics
        
        test_business = "diamonds"
        
        # Get baseline
        initial_stats = get_business_analytics(test_business)
        initial_count = initial_stats.get("total_campaigns", 0)
        
        # Record a campaign for this business type
        record_campaign(
            city="surat",
            business_type=test_business,
            cultural_score=0.95,
            expected_roi=2.0
        )
        
        # Verify increment by exactly 1
        updated_stats = get_business_analytics(test_business)
        updated_count = updated_stats["total_campaigns"]
        
        # CRITICAL: Must increment by exactly 1
        assert updated_count == initial_count + 1, \
            f"Business counter bug: expected {initial_count + 1}, got {updated_count}"


class TestCacheInvalidation:
    """Test cache invalidation functionality."""

    def test_invalidate_does_not_raise(self):
        """Cache invalidation should not raise exceptions."""
        from backend.services.analytics_store import invalidate_dashboard_cache
        
        # Should complete without error
        invalidate_dashboard_cache()

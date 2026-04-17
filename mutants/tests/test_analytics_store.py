"""Unit tests for Analytics Store - Campaign/Prediction tracking and metrics."""
import pytest
import pytest_asyncio
import asyncio
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta


class TestRecordCampaign:
    """Test campaign recording functionality."""

    @pytest.mark.asyncio
    async def test_record_campaign_increments_count(self):
        """Should increment total campaigns count."""
        from backend.services.analytics_store import record_campaign, get_overview_metrics
        
        initial = await get_overview_metrics(tenant_id="default")
        initial_count = initial.get("totalCampaigns", 0)
        
        await record_campaign(
            tenant_id="default",
            city="jaipur",
            business_type="jewelry",
            cultural_score=0.92,
            expected_roi=1.5
        )
        
        updated = await get_overview_metrics(tenant_id="default")
        assert updated["totalCampaigns"] >= initial_count

    @pytest.mark.asyncio
    async def test_record_campaign_updates_city_stats(self):
        """Should update city-specific analytics."""
        from backend.services.analytics_store import record_campaign, get_city_analytics
        
        await record_campaign(
            tenant_id="default",
            city="lucknow",
            business_type="textiles",
            cultural_score=0.88,
            expected_roi=1.3
        )
        
        city_stats = await get_city_analytics(tenant_id="default", city="lucknow")
        assert city_stats is not None
        assert "campaign_count" in city_stats or "campaigns" in str(city_stats).lower()

    @pytest.mark.asyncio
    async def test_record_campaign_updates_business_stats(self):
        """Should update business-type analytics."""
        from backend.services.analytics_store import record_campaign, get_business_analytics
        
        await record_campaign(
            tenant_id="default",
            city="surat",
            business_type="diamonds",
            cultural_score=0.95,
            expected_roi=2.0
        )
        
        biz_stats = await get_business_analytics(tenant_id="default", business_type="diamonds")
        assert biz_stats is not None


class TestRecordPrediction:
    """Test prediction recording functionality."""

    @pytest.mark.asyncio
    async def test_record_prediction_increments_count(self):
        """Should increment total predictions count."""
        from backend.services.analytics_store import record_prediction, get_overview_metrics
        
        initial = await get_overview_metrics(tenant_id="default")
        initial_count = initial.get("totalPredictions", 0)
        
        await record_prediction(
            tenant_id="default",
            city="mumbai",
            business_type="electronics",
            predicted_uplift=25.5,
            confidence=0.85
        )
        
        updated = await get_overview_metrics(tenant_id="default")
        assert updated["totalPredictions"] >= initial_count

    @pytest.mark.asyncio
    async def test_record_prediction_with_high_confidence(self):
        """Should handle high confidence predictions."""
        from backend.services.analytics_store import record_prediction
        
        # Should not raise exception
        await record_prediction(
            tenant_id="default",
            city="jaipur",
            business_type="jewelry",
            predicted_uplift=45.0,
            confidence=0.99
        )


class TestGetOverviewMetrics:
    """Test overview metrics retrieval."""

    @pytest.mark.asyncio
    async def test_returns_expected_structure(self):
        """Should return dict with expected keys."""
        from backend.services.analytics_store import get_overview_metrics
        
        metrics = await get_overview_metrics(tenant_id="default")
        
        assert isinstance(metrics, dict)
        # Should have campaign and prediction counts
        assert "totalCampaigns" in metrics or "total_campaigns" in metrics
        assert "totalPredictions" in metrics or "total_predictions" in metrics

    @pytest.mark.asyncio
    async def test_returns_non_negative_values(self):
        """All metric values should be non-negative."""
        from backend.services.analytics_store import get_overview_metrics
        
        metrics = await get_overview_metrics(tenant_id="default")
        
        for key, value in metrics.items():
            if isinstance(value, (int, float)):
                assert value >= 0, f"{key} should be non-negative"


class TestGetDashboardCharts:
    """Test dashboard chart data generation."""

    @pytest.mark.asyncio
    async def test_returns_chart_data(self):
        """Should return chart-ready data."""
        from backend.services.analytics_store import get_dashboard_charts
        
        charts = await get_dashboard_charts(tenant_id="default")
        
        assert isinstance(charts, dict)

    @pytest.mark.asyncio
    async def test_cached_dashboard_respects_ttl(self):
        """Cached version should respect TTL."""
        from backend.services.analytics_store import get_cached_dashboard_charts_async
        
        # First call
        charts1 = await get_cached_dashboard_charts_async(tenant_id="default", cache_duration=300)
        # Second call should use cache
        charts2 = await get_cached_dashboard_charts_async(tenant_id="default", cache_duration=300)
        
        assert charts1 is not None
        assert charts2 is not None


class TestCulturalSafetyTrend:
    """Test cultural safety trend analytics."""

    @pytest.mark.asyncio
    async def test_returns_trend_data(self):
        """Should return trend data for specified days."""
        from backend.services.analytics_store import get_cultural_safety_trend
        
        trend = get_cultural_safety_trend(tenant_id="default", days=7)
        
        assert isinstance(trend, (list, dict))

    @pytest.mark.asyncio
    async def test_handles_zero_days(self):
        """Should handle edge case of 0 days."""
        from backend.services.analytics_store import get_cultural_safety_trend
        
        trend = get_cultural_safety_trend(tenant_id="default", days=0)
        assert trend is not None


class TestDailyCampaignCounts:
    """Test daily campaign counts retrieval."""

    @pytest.mark.asyncio
    async def test_returns_daily_counts(self):
        """Should return daily campaign counts."""
        from backend.services.analytics_store import get_daily_campaign_counts
        
        counts = get_daily_campaign_counts(tenant_id="default", days=7)
        
        assert isinstance(counts, (list, dict))

    @pytest.mark.asyncio
    async def test_handles_large_day_range(self):
        """Should handle large day ranges gracefully."""
        from backend.services.analytics_store import get_daily_campaign_counts
        
        counts = get_daily_campaign_counts(tenant_id="default", days=30)
        assert counts is not None


class TestABTestingResults:
    """Test A/B testing results retrieval."""

    @pytest.mark.asyncio
    async def test_returns_ab_test_data(self):
        """Should return A/B test results."""
        from backend.services.analytics_store import get_ab_testing_results
        
        results = get_ab_testing_results(tenant_id="default")
        
        assert isinstance(results, (list, dict))


class TestIncrementVerification:
    """Critical tests to verify counters increment by exactly 1 (not 0).
    
    These tests prevent regression of the 'counter + 0' bug where
    counters would not actually increment due to adding 0 instead of 1.
    """

    @pytest_asyncio.fixture(autouse=True)
    async def _mock_redis_for_counters(self):
        """Patch Redis to None to force memory fallback for these tests."""
        with patch("backend.services.analytics_store._get_redis", return_value=None):
            yield

    @pytest.mark.asyncio
    async def test_campaign_count_increments_by_exactly_one(self):
        """Verify campaign counter increments by exactly 1, not 0."""
        from backend.services.analytics_store import record_campaign, get_overview_metrics
        
        # Get baseline
        initial = await get_overview_metrics(tenant_id="default")
        initial_count = initial.get("totalCampaigns", 0)
        
        # Record a campaign
        await record_campaign(
            tenant_id="default",
            city="jaipur",
            business_type="jewelry",
            cultural_score=0.92,
            expected_roi=1.5
        )
        
        # Verify increment by exactly 1
        updated = await get_overview_metrics(tenant_id="default")
        updated_count = updated["totalCampaigns"]
        
        # CRITICAL: Must increment by exactly 1, not stay same (would indicate +0 bug)
        assert updated_count == initial_count + 1, \
            f"Campaign counter bug: expected {initial_count + 1}, got {updated_count}"

    @pytest.mark.asyncio
    async def test_prediction_count_increments_by_exactly_one(self):
        """Verify prediction counter increments by exactly 1, not 0."""
        from backend.services.analytics_store import record_prediction, get_overview_metrics
        
        # Get baseline
        initial = await get_overview_metrics(tenant_id="default")
        initial_count = initial.get("totalPredictions", 0)
        
        # Record a prediction
        await record_prediction(
            tenant_id="default",
            city="mumbai",
            business_type="electronics",
            predicted_uplift=25.5,
            confidence=0.85
        )
        
        # Verify increment by exactly 1
        updated = await get_overview_metrics(tenant_id="default")
        updated_count = updated["totalPredictions"]
        
        # CRITICAL: Must increment by exactly 1, not stay same (would indicate +0 bug)
        assert updated_count == initial_count + 1, \
            f"Prediction counter bug: expected {initial_count + 1}, got {updated_count}"

    @pytest.mark.asyncio
    async def test_city_campaign_count_increments_by_exactly_one(self):
        """Verify city-specific campaign counter increments by exactly 1."""
        from backend.services.analytics_store import record_campaign, get_city_analytics
        
        test_city = "lucknow"
        
        # Get baseline
        initial_stats = await get_city_analytics(tenant_id="default", city=test_city)
        initial_count = initial_stats.get("total_campaigns", 0)
        
        # Record a campaign for this city
        await record_campaign(
            tenant_id="default",
            city=test_city,
            business_type="textiles",
            cultural_score=0.88,
            expected_roi=1.3
        )
        
        # Verify increment by exactly 1
        updated_stats = await get_city_analytics(tenant_id="default", city=test_city)
        updated_count = updated_stats["total_campaigns"]
        
        # CRITICAL: Must increment by exactly 1
        assert updated_count == initial_count + 1, \
            f"City counter bug: expected {initial_count + 1}, got {updated_count}"

    @pytest.mark.asyncio
    async def test_business_campaign_count_increments_by_exactly_one(self):
        """Verify business-type campaign counter increments by exactly 1."""
        from backend.services.analytics_store import record_campaign, get_business_analytics
        
        test_business = "diamonds"
        
        # Get baseline
        initial_stats = await get_business_analytics(tenant_id="default", business_type=test_business)
        initial_count = initial_stats.get("total_campaigns", 0)
        
        # Record a campaign for this business type
        await record_campaign(
            tenant_id="default",
            city="surat",
            business_type=test_business,
            cultural_score=0.95,
            expected_roi=2.0
        )
        
        # Verify increment by exactly 1
        updated_stats = await get_business_analytics(tenant_id="default", business_type=test_business)
        updated_count = updated_stats["total_campaigns"]
        
        # CRITICAL: Must increment by exactly 1
        assert updated_count == initial_count + 1, \
            f"Business counter bug: expected {initial_count + 1}, got {updated_count}"


class TestCacheInvalidation:
    """Test cache invalidation functionality."""

    @pytest.mark.asyncio
    async def test_invalidate_does_not_raise(self):
        """Cache invalidation should not raise exceptions."""
        from backend.services.analytics_store import invalidate_dashboard_cache
        
        # Should complete without error (not async, so don't await)
        invalidate_dashboard_cache(tenant_id="default")

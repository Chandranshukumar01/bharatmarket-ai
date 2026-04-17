"""Unit tests for analytics services.

Tests analytics aggregation and reporting functionality.
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch


class TestAnalyticsAggregator:
    """Test analytics data aggregation."""
    
    @pytest.fixture
    def sample_campaigns(self):
        """Create sample campaign data."""
        return [
            {
                "id": "1",
                "city": "jaipur",
                "festival": "diwali_2024",
                "budget": 25000,
                "created_at": datetime.utcnow(),
                "roi": 2.5,
            },
            {
                "id": "2",
                "city": "jaipur",
                "festival": "diwali_2024",
                "budget": 30000,
                "created_at": datetime.utcnow(),
                "roi": 3.0,
            },
            {
                "id": "3",
                "city": "surat",
                "festival": "navratri_2024",
                "budget": 40000,
                "created_at": datetime.utcnow(),
                "roi": 1.8,
            },
        ]
    
    def test_aggregate_by_city(self, sample_campaigns):
        """Test aggregation by city."""
        from backend.services.analytics import aggregate_by_city
        
        result = aggregate_by_city(sample_campaigns)
        
        assert "jaipur" in result
        assert "surat" in result
        assert result["jaipur"]["count"] == 2
        assert result["surat"]["count"] == 1
    
    def test_aggregate_by_festival(self, sample_campaigns):
        """Test aggregation by festival."""
        from backend.services.analytics import aggregate_by_festival
        
        result = aggregate_by_festival(sample_campaigns)
        
        assert "diwali_2024" in result
        assert "navratri_2024" in result
    
    def test_calculate_average_roi(self, sample_campaigns):
        """Test ROI calculation."""
        from backend.services.analytics import calculate_average_roi
        
        avg_roi = calculate_average_roi(sample_campaigns)
        
        # (2.5 + 3.0 + 1.8) / 3 = 2.433...
        assert abs(avg_roi - 2.43) < 0.01
    
    def test_budget_distribution(self, sample_campaigns):
        """Test budget distribution analysis."""
        from backend.services.analytics import calculate_budget_distribution
        
        distribution = calculate_budget_distribution(sample_campaigns)
        
        assert "total" in distribution
        assert distribution["total"] == 95000  # 25000 + 30000 + 40000
        assert "average" in distribution


class TestAnalyticsFiltering:
    """Test analytics filtering capabilities."""
    
    @pytest.fixture
    def sample_campaigns(self):
        """Create campaigns with different dates."""
        now = datetime.utcnow()
        return [
            {
                "id": "1",
                "city": "jaipur",
                "created_at": now - timedelta(days=5),
            },
            {
                "id": "2",
                "city": "jaipur",
                "created_at": now - timedelta(days=15),
            },
            {
                "id": "3",
                "city": "jaipur",
                "created_at": now - timedelta(days=35),
            },
        ]
    
    def test_filter_by_date_range(self, sample_campaigns):
        """Test filtering campaigns by date range."""
        from backend.services.analytics import filter_by_date_range
        
        now = datetime.utcnow()
        start = now - timedelta(days=10)
        end = now
        
        filtered = filter_by_date_range(sample_campaigns, start, end)
        
        # Only campaign 1 is within last 10 days
        assert len(filtered) == 1
        assert filtered[0]["id"] == "1"
    
    def test_filter_by_city(self, sample_campaigns):
        """Test filtering by city."""
        from backend.services.analytics import filter_by_city
        
        # Add a different city
        sample_campaigns.append({
            "id": "4",
            "city": "surat",
            "created_at": datetime.utcnow(),
        })
        
        filtered = filter_by_city(sample_campaigns, "jaipur")
        
        assert len(filtered) == 3
        assert all(c["city"] == "jaipur" for c in filtered)


class TestAttributionTracking:
    """Test attribution tracking functionality."""
    
    async def test_track_campaign_attribution(self):
        """Test campaign to purchase attribution."""
        pytest.skip("Requires Neo4j setup")
    
    async def test_calculate_attribution_value(self):
        """Test attribution value calculation."""
        pytest.skip("Requires Neo4j setup")


class TestMetricsCalculation:
    """Test metrics calculations."""
    
    def test_conversion_rate(self):
        """Test conversion rate calculation."""
        from backend.services.analytics import calculate_conversion_rate
        
        sent = 1000
        converted = 150
        
        rate = calculate_conversion_rate(sent, converted)
        
        assert rate == 15.0  # 150/1000 * 100
    
    def test_ctr_calculation(self):
        """Test click-through rate calculation."""
        from backend.services.analytics import calculate_ctr
        
        impressions = 10000
        clicks = 500
        
        ctr = calculate_ctr(impressions, clicks)
        
        assert ctr == 5.0  # 500/10000 * 100
    
    def test_roas_calculation(self):
        """Test Return on Ad Spend calculation."""
        from backend.services.analytics import calculate_roas
        
        revenue = 50000
        ad_spend = 25000
        
        roas = calculate_roas(revenue, ad_spend)
        
        assert roas == 2.0  # 50000/25000


class TestChartDataGeneration:
    """Test chart data generation for frontend."""
    
    def test_revenue_chart_data(self):
        """Test revenue chart data format."""
        from backend.services.analytics import generate_revenue_chart_data
        
        data = [
            {"date": "2024-01", "revenue": 10000},
            {"date": "2024-02", "revenue": 15000},
        ]
        
        chart_data = generate_revenue_chart_data(data)
        
        assert "labels" in chart_data
        assert "datasets" in chart_data
        assert len(chart_data["labels"]) == 2
    
    def test_campaign_performance_chart(self):
        """Test campaign performance chart data."""
        from backend.services.analytics import generate_campaign_performance_chart
        
        campaigns = [
            {"name": "Diwali 1", "roi": 2.5},
            {"name": "Diwali 2", "roi": 3.0},
        ]
        
        chart_data = generate_campaign_performance_chart(campaigns)
        
        assert "labels" in chart_data
        assert chart_data["labels"] == ["Diwali 1", "Diwali 2"]

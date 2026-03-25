"""Targeted coverage for campaign_conversion_tracker.py."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from backend.services.campaign_conversion_tracker import CampaignConversionTracker, get_conversion_tracker


class TestCampaignConversionTrackerCoverage:

    @pytest.mark.asyncio
    async def test_record_outcome_success(self):
        tracker = CampaignConversionTracker()
        
        # We need mock_campaign to be returned by session.get
        mock_campaign = MagicMock()
        mock_campaign.city = "jaipur"
        
        with patch("backend.services.campaign_conversion_tracker.get_async_session") as mock_session_ctx:
            mock_session = AsyncMock()
            mock_session.get.return_value = mock_campaign
            mock_session_ctx.return_value.__aenter__.return_value = mock_session
            
            metrics = {
                "impressions": 1000,
                "clicks": 100,
                "conversions": 10,
                "revenue": 5000.0,
                "spend": 1000.0
            }
            
            # We mock the CampaignOutcome CONSTRUCTOR (the class itself) 
            # only for record_outcome which instantiates it.
            # But we don't mock it globally for the whole module.
            with patch("backend.services.campaign_conversion_tracker.CampaignOutcome") as mock_outcome_cls:
                mock_outcome_instance = MagicMock()
                mock_outcome_instance.id = 123
                mock_outcome_instance.revenue = 5000.0
                mock_outcome_instance.spend = 1000.0
                mock_outcome_cls.return_value = mock_outcome_instance
                
                result = await tracker.record_outcome(campaign_run_id=1, metrics=metrics)
                assert result == 123
                assert mock_session.add.called
                assert mock_session.commit.called

    @pytest.mark.asyncio
    async def test_get_campaign_performance_success(self):
        tracker = CampaignConversionTracker()
        
        with patch("backend.services.campaign_conversion_tracker.get_async_session") as mock_session_ctx:
            mock_session = AsyncMock()
            
            # Create a mock row with the expected attributes
            mock_row = MagicMock()
            mock_row.total_impressions = 1000
            mock_row.total_clicks = 100
            mock_row.total_conversions = 10
            mock_row.total_revenue = 5000.0
            mock_row.total_spend = 1000.0
            mock_row.avg_engagement = 4.5
            mock_row.record_count = 1
            
            mock_result = MagicMock()
            mock_result.fetchone.return_value = mock_row
            mock_session.execute.return_value = mock_result
            mock_session_ctx.return_value.__aenter__.return_value = mock_session
            
            # No CampaignOutcome patch here!
            performance = await tracker.get_campaign_performance(campaign_run_id=1)
            assert performance["total_revenue_inr"] == 5000.0
            assert performance["roas"] == 5.0
            assert performance["profitable"] is True

    @pytest.mark.asyncio
    async def test_get_channel_analytics(self):
        tracker = CampaignConversionTracker()
        with patch("backend.services.campaign_conversion_tracker.get_async_session") as mock_session_ctx:
            mock_session = AsyncMock()
            
            mock_row = MagicMock()
            mock_row.channel = "whatsapp"
            mock_row.revenue = 2000.0
            mock_row.spend = 500.0
            mock_row.impressions = 500
            mock_row.clicks = 50
            mock_row.conversions = 5
            
            mock_result = MagicMock()
            mock_result.fetchall.return_value = [mock_row]
            mock_session.execute.return_value = mock_result
            mock_session_ctx.return_value.__aenter__.return_value = mock_session
            
            analytics = await tracker.get_channel_analytics(campaign_run_id=1)
            assert len(analytics) == 1
            assert analytics[0]["channel"] == "whatsapp"
            assert analytics[0]["roas"] == 4.0

    @pytest.mark.asyncio
    async def test_get_city_comparison(self):
        tracker = CampaignConversionTracker()
        with patch("backend.services.campaign_conversion_tracker.get_async_session") as mock_session_ctx:
            mock_session = AsyncMock()
            
            mock_row = MagicMock()
            mock_row.city = "jaipur"
            mock_row.total_revenue = 10000.0
            mock_row.total_spend = 2000.0
            mock_row.total_conversions = 20
            mock_row.campaign_count = 5
            
            mock_result = MagicMock()
            mock_result.fetchall.return_value = [mock_row]
            mock_session.execute.return_value = mock_result
            mock_session_ctx.return_value.__aenter__.return_value = mock_session
            
            comparison = await tracker.get_city_comparison()
            assert len(comparison) == 1
            assert comparison[0]["city"] == "jaipur"
            assert comparison[0]["roas"] == 5.0

    def test_get_conversion_tracker_singleton(self):
        t1 = get_conversion_tracker()
        t2 = get_conversion_tracker()
        assert t1 is t2

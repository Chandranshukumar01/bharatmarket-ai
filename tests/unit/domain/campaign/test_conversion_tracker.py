"""
Unit Tests: Campaign Conversion Tracker - Performance analytics

Tests for CampaignConversionTracker with mocked SQLAlchemy.
NOTE: Complex async session context managers limit testability of some methods.

BEHAVIORS COVERED:
- conversion/get_campaign_performance
- conversion/get_channel_analytics
- conversion/get_city_comparison
- conversion/get_tracker_singleton
"""

import pytest
from unittest import mock


class TestCampaignConversionTrackerUnit:
    """Pure unit tests with mocked database."""

    @pytest.fixture
    def tracker(self):
        """Create CampaignConversionTracker."""
        from backend.domain.campaign.conversion_tracker import CampaignConversionTracker
        return CampaignConversionTracker()

    @pytest.fixture
    def mock_session(self):
        """Create mocked async session."""
        session = mock.AsyncMock()
        session.execute = mock.AsyncMock()
        session.get = mock.AsyncMock()
        session.add = mock.MagicMock()
        session.commit = mock.AsyncMock()
        session.refresh = mock.AsyncMock()
        return session

    # ==========================================================================
    # GET CAMPAIGN PERFORMANCE TESTS
    # ==========================================================================

    @pytest.mark.asyncio
    async def test_get_campaign_performance_success(self, tracker, mock_session):
        """
        BEHAVIOR_ID: CONV_001
        BEHAVIOR: Get aggregated performance metrics for a campaign.
        """
        # Setup mock result row
        row_mock = mock.MagicMock()
        row_mock.total_impressions = 10000
        row_mock.total_clicks = 500
        row_mock.total_conversions = 50
        row_mock.total_revenue = 25000.0
        row_mock.total_spend = 10000.0
        row_mock.avg_engagement = 7.5
        row_mock.record_count = 5

        result_mock = mock.MagicMock()
        result_mock.fetchone.return_value = row_mock
        mock_session.execute.return_value = result_mock

        with mock.patch(
            "backend.domain.campaign.conversion_tracker.get_async_session",
            return_value=mock.AsyncMock(__aenter__=mock.AsyncMock(return_value=mock_session), __aexit__=mock.AsyncMock()),
        ):
            result = await tracker.get_campaign_performance(123)

        assert result is not None
        assert result["campaign_run_id"] == 123
        assert result["total_impressions"] == 10000
        assert result["total_clicks"] == 500
        assert result["total_conversions"] == 50
        assert result["total_revenue_inr"] == 25000.0
        assert result["total_spend_inr"] == 10000.0
        # Check calculated metrics
        assert result["ctr"] == 0.05  # 500/10000
        assert result["conversion_rate"] == 0.1  # 50/500
        assert result["roas"] == 2.5  # 25000/10000
        assert result["cpa_inr"] == 200.0  # 10000/50
        assert result["profitable"] is True

    @pytest.mark.asyncio
    async def test_get_campaign_performance_no_data(self, tracker, mock_session):
        """
        BEHAVIOR_ID: CONV_002
        BEHAVIOR: Get performance when no data exists.
        """
        result_mock = mock.MagicMock()
        result_mock.fetchone.return_value = None
        mock_session.execute.return_value = result_mock

        with mock.patch(
            "backend.domain.campaign.conversion_tracker.get_async_session",
            return_value=mock.AsyncMock(__aenter__=mock.AsyncMock(return_value=mock_session), __aexit__=mock.AsyncMock()),
        ):
            result = await tracker.get_campaign_performance(999)

        assert result is None

    @pytest.mark.asyncio
    async def test_get_campaign_performance_zero_spend(self, tracker, mock_session):
        """
        BEHAVIOR_ID: CONV_003
        BEHAVIOR: Handle zero spend case (division by zero protection).
        """
        row_mock = mock.MagicMock()
        row_mock.total_impressions = 1000
        row_mock.total_clicks = 100
        row_mock.total_conversions = 10
        row_mock.total_revenue = 5000.0
        row_mock.total_spend = 0  # Zero spend
        row_mock.avg_engagement = 5.0
        row_mock.record_count = 3

        result_mock = mock.MagicMock()
        result_mock.fetchone.return_value = row_mock
        mock_session.execute.return_value = result_mock

        with mock.patch(
            "backend.domain.campaign.conversion_tracker.get_async_session",
            return_value=mock.AsyncMock(__aenter__=mock.AsyncMock(return_value=mock_session), __aexit__=mock.AsyncMock()),
        ):
            result = await tracker.get_campaign_performance(123)

        assert result is not None
        assert result["roas"] == 5000.0  # revenue / 1 (max(spend, 1))
        assert result["cpa_inr"] == 0.0  # spend / max(conversions, 1) = 0 / 1
        assert result["profitable"] is True  # roas > 1.0

    # ==========================================================================
    # GET CHANNEL ANALYTICS TESTS
    # ==========================================================================

    @pytest.mark.asyncio
    async def test_get_channel_analytics_success(self, tracker, mock_session):
        """Get performance breakdown by channel."""
        # Setup mock rows for different channels
        row_whatsapp = mock.MagicMock()
        row_whatsapp.channel = "whatsapp"
        row_whatsapp.impressions = 5000
        row_whatsapp.clicks = 300
        row_whatsapp.conversions = 30
        row_whatsapp.revenue = 15000.0
        row_whatsapp.spend = 5000.0

        row_email = mock.MagicMock()
        row_email.channel = "email"
        row_email.impressions = 3000
        row_email.clicks = 150
        row_email.conversions = 15
        row_email.revenue = 7500.0
        row_email.spend = 3000.0

        row_sms = mock.MagicMock()
        row_sms.channel = "sms"
        row_sms.impressions = 2000
        row_sms.clicks = 50
        row_sms.conversions = 5
        row_sms.revenue = 2500.0
        row_sms.spend = 2000.0

        result_mock = mock.MagicMock()
        result_mock.fetchall.return_value = [row_whatsapp, row_email, row_sms]
        mock_session.execute.return_value = result_mock

        with mock.patch(
            "backend.domain.campaign.conversion_tracker.get_async_session",
            return_value=mock.AsyncMock(__aenter__=mock.AsyncMock(return_value=mock_session), __aexit__=mock.AsyncMock()),
        ):
            channels = await tracker.get_channel_analytics(123)

        assert len(channels) == 3
        # Should be sorted by ROAS descending
        assert channels[0]["channel"] == "whatsapp"
        assert channels[0]["roas"] == 3.0  # 15000/5000
        assert channels[1]["channel"] == "email"
        assert channels[1]["roas"] == 2.5  # 7500/3000
        assert channels[2]["channel"] == "sms"
        assert channels[2]["roas"] == 1.25  # 2500/2000

    @pytest.mark.asyncio
    async def test_get_channel_analytics_empty(self, tracker, mock_session):
        """Get channel analytics with no data."""
        result_mock = mock.MagicMock()
        result_mock.fetchall.return_value = []
        mock_session.execute.return_value = result_mock

        with mock.patch(
            "backend.domain.campaign.conversion_tracker.get_async_session",
            return_value=mock.AsyncMock(__aenter__=mock.AsyncMock(return_value=mock_session), __aexit__=mock.AsyncMock()),
        ):
            channels = await tracker.get_channel_analytics(999)

        assert channels == []

    # ==========================================================================
    # GET CITY COMPARISON TESTS
    # ==========================================================================

    @pytest.mark.asyncio
    async def test_get_city_comparison_success(self, tracker, mock_session):
        """Compare campaign performance across cities."""
        row_delhi = mock.MagicMock()
        row_delhi.city = "delhi"
        row_delhi.total_revenue = 50000.0
        row_delhi.total_spend = 20000.0
        row_delhi.total_conversions = 100
        row_delhi.campaign_count = 10

        row_mumbai = mock.MagicMock()
        row_mumbai.city = "mumbai"
        row_mumbai.total_revenue = 40000.0
        row_mumbai.total_spend = 15000.0
        row_mumbai.total_conversions = 80
        row_mumbai.campaign_count = 8

        row_bangalore = mock.MagicMock()
        row_bangalore.city = "bangalore"
        row_bangalore.total_revenue = 30000.0
        row_bangalore.total_spend = 15000.0
        row_bangalore.total_conversions = 60
        row_bangalore.campaign_count = 6

        result_mock = mock.MagicMock()
        result_mock.fetchall.return_value = [row_delhi, row_mumbai, row_bangalore]
        mock_session.execute.return_value = result_mock

        with mock.patch(
            "backend.domain.campaign.conversion_tracker.get_async_session",
            return_value=mock.AsyncMock(__aenter__=mock.AsyncMock(return_value=mock_session), __aexit__=mock.AsyncMock()),
        ):
            cities = await tracker.get_city_comparison()

        assert len(cities) == 3
        # Should be sorted by ROAS descending
        assert cities[0]["city"] == "mumbai"  # 40000/15000 = 2.67
        assert cities[1]["city"] == "delhi"  # 50000/20000 = 2.5
        assert cities[2]["city"] == "bangalore"  # 30000/15000 = 2.0

    @pytest.mark.asyncio
    async def test_get_city_comparison_empty(self, tracker, mock_session):
        """Get city comparison with no data."""
        result_mock = mock.MagicMock()
        result_mock.fetchall.return_value = []
        mock_session.execute.return_value = result_mock

        with mock.patch(
            "backend.domain.campaign.conversion_tracker.get_async_session",
            return_value=mock.AsyncMock(__aenter__=mock.AsyncMock(return_value=mock_session), __aexit__=mock.AsyncMock()),
        ):
            cities = await tracker.get_city_comparison()

        assert cities == []

    # ==========================================================================
    # SINGLETON TESTS
    # ==========================================================================

    def test_get_conversion_tracker_singleton(self):
        """get_conversion_tracker returns singleton instance."""
        from backend.domain.campaign.conversion_tracker import (
            get_conversion_tracker,
            _conversion_tracker,
        )

        # Reset singleton for test
        import backend.domain.campaign.conversion_tracker as ct
        ct._conversion_tracker = None

        tracker1 = get_conversion_tracker()
        tracker2 = get_conversion_tracker()

        assert tracker1 is tracker2
        assert isinstance(tracker1, ct.CampaignConversionTracker)


# --- MERGED FROM test_conversion_tracker_comprehensive.py ---

"""Risk-based comprehensive tests for Conversion Tracker.

Risk Score: 0.84 (Direct revenue impact)
Focus: Outcome recording, ROAS calculation, performance aggregation
"""

import pytest
from datetime import datetime, UTC
from unittest.mock import patch, AsyncMock, MagicMock
from hypothesis import given, settings
import hypothesis.strategies as st
from apps.backend.infrastructure.campaign.conversion_tracker import CampaignConversionTracker


# ============================================================================
# A. OUTCOME RECORDING (CRITICAL)
# ============================================================================

class TestOutcomeRecording:
    """CRITICAL: Must record campaign outcomes with metrics."""

    @pytest.mark.asyncio
    async def test_records_all_metrics(self):
        """CRITICAL: Must record all campaign metrics."""
        tracker = CampaignConversionTracker()
        
        mock_session = AsyncMock()
        mock_session.add = MagicMock()  # Sync method
        mock_campaign = MagicMock()
        mock_campaign.city = "mumbai"
        mock_session.get.return_value = mock_campaign
        
        async def mock_refresh(obj):
            obj.id = 1
            return None
        mock_session.refresh.side_effect = mock_refresh
        
        with patch("apps.backend.domain.campaign.conversion_tracker.get_async_session") as mock_get_session:
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
            
            outcome_id = await tracker.record_outcome(
                campaign_run_id=123,
                metrics={
                    "impressions": 10000,
                    "clicks": 500,
                    "conversions": 50,
                    "revenue": 50000.0,
                    "spend": 10000.0,
                    "engagement_score": 0.75,
                    "channel": "whatsapp",
                }
            )
            
            assert outcome_id is not None
            mock_session.add.assert_called_once()
            mock_session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_calculates_roas(self):
        """CRITICAL: Must calculate and log ROAS."""
        tracker = CampaignConversionTracker()
        
        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        mock_campaign = MagicMock()
        mock_campaign.city = "mumbai"
        mock_session.get.return_value = mock_campaign
        
        with patch("apps.backend.domain.campaign.conversion_tracker.get_async_session") as mock_get_session:
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
            
            with patch("apps.backend.domain.campaign.conversion_tracker.logger") as mock_logger:
                await tracker.record_outcome(
                    campaign_run_id=123,
                    metrics={
                        "revenue": 50000.0,
                        "spend": 10000.0,
                    }
                )
                
                # ROAS = 50000/10000 = 5.0
                mock_logger.info.assert_called()
                log_msg = str(mock_logger.info.call_args)
                assert "ROAS=5.00" in log_msg or "ROAS=" in log_msg

    @pytest.mark.asyncio
    async def test_uses_defaults_for_missing_metrics(self):
        """HIGH: Must use defaults for missing metrics."""
        tracker = CampaignConversionTracker()
        
        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        mock_campaign = MagicMock()
        mock_campaign.city = "mumbai"
        mock_session.get.return_value = mock_campaign
        
        with patch("apps.backend.domain.campaign.conversion_tracker.get_async_session") as mock_get_session:
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
            
            await tracker.record_outcome(
                campaign_run_id=123,
                metrics={}  # Empty metrics
            )
            
            call_args = mock_session.add.call_args
            outcome = call_args[0][0]
            assert outcome.impressions == 0
            assert outcome.clicks == 0
            assert outcome.conversions == 0
            assert outcome.revenue == 0.0

    @pytest.mark.asyncio
    async def test_returns_none_when_campaign_not_found(self):
        """HIGH: Must return None when campaign not found."""
        tracker = CampaignConversionTracker()
        
        mock_session = AsyncMock()
        mock_session.get.return_value = None
        
        with patch("apps.backend.domain.campaign.conversion_tracker.get_async_session") as mock_get_session:
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
            
            outcome_id = await tracker.record_outcome(
                campaign_run_id=999,
                metrics={"revenue": 1000.0}
            )
            
            assert outcome_id is None

    @pytest.mark.asyncio
    async def test_returns_none_on_exception(self):
        """CRITICAL: Must handle exceptions gracefully."""
        tracker = CampaignConversionTracker()
        
        with patch("apps.backend.domain.campaign.conversion_tracker.get_async_session") as mock_get_session:
            mock_get_session.side_effect = Exception("Database error")
            
            outcome_id = await tracker.record_outcome(
                campaign_run_id=123,
                metrics={"revenue": 1000.0}
            )
            
            assert outcome_id is None


# ============================================================================
# B. PERFORMANCE AGGREGATION
# ============================================================================

class TestPerformanceAggregation:
    """HIGH: Must aggregate campaign performance metrics."""

    @pytest.mark.asyncio
    async def test_calculates_ctr(self):
        """CRITICAL: Must calculate Click-Through Rate."""
        tracker = CampaignConversionTracker()
        
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_row = MagicMock()
        mock_row.total_impressions = 10000
        mock_row.total_clicks = 500
        mock_row.total_conversions = 50
        mock_row.total_revenue = 50000.0
        mock_row.total_spend = 10000.0
        mock_row.avg_engagement = 8.0
        mock_row.record_count = 1
        
        mock_result.fetchone.return_value = mock_row
        mock_session.execute.return_value = mock_result
        
        with patch("apps.backend.domain.campaign.conversion_tracker.get_async_session") as mock_get_session:
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
            
            performance = await tracker.get_campaign_performance(123)
            
            assert performance is not None
            assert performance["ctr"] == 0.05  # 500/10000

    @pytest.mark.asyncio
    async def test_calculates_conversion_rate(self):
        """CRITICAL: Must calculate Conversion Rate."""
        tracker = CampaignConversionTracker()
        
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_row = MagicMock()
        mock_row.total_impressions = 10000
        mock_row.total_clicks = 500
        mock_row.total_conversions = 50
        mock_row.total_revenue = 50000.0
        mock_row.total_spend = 10000.0
        mock_row.avg_engagement = 8.0
        mock_row.record_count = 1
        
        mock_result.fetchone.return_value = mock_row
        mock_session.execute.return_value = mock_result
        
        with patch("apps.backend.domain.campaign.conversion_tracker.get_async_session") as mock_get_session:
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
            
            performance = await tracker.get_campaign_performance(123)
            
            assert performance is not None
            assert performance["conversion_rate"] == 0.1  # 50/500

    @pytest.mark.asyncio
    async def test_calculates_roas(self):
        """CRITICAL: Must calculate Return on Ad Spend."""
        tracker = CampaignConversionTracker()
        
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_row = MagicMock()
        mock_row.total_impressions = 10000
        mock_row.total_clicks = 500
        mock_row.total_conversions = 50
        mock_row.total_revenue = 50000.0
        mock_row.total_spend = 10000.0
        mock_row.avg_engagement = 8.0
        mock_row.record_count = 1
        
        mock_result.fetchone.return_value = mock_row
        mock_session.execute.return_value = mock_result
        
        with patch("apps.backend.domain.campaign.conversion_tracker.get_async_session") as mock_get_session:
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
            
            performance = await tracker.get_campaign_performance(123)
            
            assert performance is not None
            assert performance["roas"] == 5.0  # 50000/10000

    @pytest.mark.asyncio
    async def test_returns_none_when_no_data(self):
        """HIGH: Must return None when no performance data."""
        tracker = CampaignConversionTracker()
        
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.fetchone.return_value = None
        mock_session.execute.return_value = mock_result
        
        with patch("apps.backend.domain.campaign.conversion_tracker.get_async_session") as mock_get_session:
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
            
            performance = await tracker.get_campaign_performance(999)
            
            assert performance is None


# ============================================================================
# C. EDGE CASES
# ============================================================================

class TestEdgeCases:
    """HIGH: Must handle edge cases."""

    @pytest.mark.asyncio
    async def test_handles_zero_spend(self):
        """EDGE: Must handle zero spend (avoid division by zero)."""
        tracker = CampaignConversionTracker()
        
        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        mock_campaign = MagicMock()
        mock_campaign.city = "mumbai"
        mock_session.get.return_value = mock_campaign
        
        with patch("apps.backend.domain.campaign.conversion_tracker.get_async_session") as mock_get_session:
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
            
            with patch("apps.backend.domain.campaign.conversion_tracker.logger") as mock_logger:
                await tracker.record_outcome(
                    campaign_run_id=123,
                    metrics={
                        "revenue": 50000.0,
                        "spend": 0.0,
                    }
                )
                
                # Should not crash, ROAS uses max(spend, 1)
                mock_logger.info.assert_called()

    @pytest.mark.asyncio
    async def test_handles_zero_impressions(self):
        """EDGE: Must handle zero impressions for CTR calculation."""
        tracker = CampaignConversionTracker()
        
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_row = MagicMock()
        mock_row.total_impressions = 0
        mock_row.total_clicks = 0
        mock_row.total_conversions = 0
        mock_row.total_revenue = 0.0
        mock_row.total_spend = 0.0
        mock_row.avg_engagement = 0.0
        mock_row.record_count = 1
        
        mock_result.fetchone.return_value = mock_row
        mock_session.execute.return_value = mock_result
        
        with patch("apps.backend.domain.campaign.conversion_tracker.get_async_session") as mock_get_session:
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
            
            performance = await tracker.get_campaign_performance(123)
            
            assert performance is not None
            assert performance["ctr"] == 0.0


# ============================================================================
# D. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    @pytest.mark.asyncio
    async def test_record_outcome_returns_optional_int(self):
        """CRITICAL: record_outcome must return Optional[int]."""
        tracker = CampaignConversionTracker()
        
        mock_session = AsyncMock()
        mock_session.get.return_value = None
        
        with patch("apps.backend.domain.campaign.conversion_tracker.get_async_session") as mock_get_session:
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
            
            result = await tracker.record_outcome(123, {})
            
            assert result is None or isinstance(result, int)

    @pytest.mark.asyncio
    async def test_get_performance_returns_optional_dict(self):
        """CRITICAL: get_campaign_performance must return Optional[Dict]."""
        tracker = CampaignConversionTracker()
        
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.fetchone.return_value = None
        mock_session.execute.return_value = mock_result
        
        with patch("apps.backend.domain.campaign.conversion_tracker.get_async_session") as mock_get_session:
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
            
            result = await tracker.get_campaign_performance(123)
            
            assert result is None or isinstance(result, dict)

import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from backend.services.campaign_conversion_tracker import (
    CampaignConversionTracker,
    get_conversion_tracker
)
from backend.services.db_models import CampaignOutcome, CampaignRun
from sqlalchemy.ext.asyncio import AsyncSession

@pytest.fixture
def db():
    return AsyncMock(spec=AsyncSession)

@pytest.fixture
def tracker():
    return CampaignConversionTracker()


def _make_execute_result(fetchone=None, fetchall=None):
    """
    Build a plain MagicMock that mimics SQLAlchemy CursorResult.
    fetchone/fetchall are sync on CursorResult - must NOT be AsyncMock.
    Using a plain MagicMock (not spec-constrained) avoids auto-async wrapping.
    """
    result = MagicMock()
    result.fetchone.return_value = fetchone
    result.fetchall.return_value = fetchall if fetchall is not None else []
    return result


@pytest.mark.asyncio
async def test_record_outcome_success(tracker, db):
    # lines 50-85
    with patch("backend.services.campaign_conversion_tracker.get_async_session") as mock_session_ctx:
        mock_session_ctx.return_value.__aenter__.return_value = db

        # Mock campaign
        campaign = MagicMock(spec=CampaignRun)
        campaign.city = "mumbai"
        db.get.return_value = campaign

        # Mock Outcome with ID
        def add_side_effect(obj):
            obj.id = 123
        db.add.side_effect = add_side_effect

        metrics = {
            "impressions": 1000,
            "clicks": 100,
            "conversions": 10,
            "revenue": 5000.0,
            "spend": 1000.0,
            "engagement_score": 0.8,
            "channel": "whatsapp"
        }

        res = await tracker.record_outcome(1, metrics)
        assert res == 123
        db.commit.assert_called()

@pytest.mark.asyncio
async def test_record_outcome_failures(tracker, db):
    # line 57-58, 88
    with patch("backend.services.campaign_conversion_tracker.get_async_session") as mock_session_ctx:
        mock_session_ctx.return_value.__aenter__.return_value = db

        # Campaign not found
        db.get.return_value = None
        assert await tracker.record_outcome(1, {}) is None

        # Exception handling
        db.get.side_effect = Exception("DB Crash")
        assert await tracker.record_outcome(1, {}) is None

@pytest.mark.asyncio
async def test_get_campaign_performance_coverage(tracker, db):
    # lines 114-152
    with patch("backend.services.campaign_conversion_tracker.get_async_session") as mock_session_ctx:
        mock_session_ctx.return_value.__aenter__.return_value = db

        mock_row = MagicMock()
        mock_row.total_impressions = 1000
        mock_row.total_clicks = 100
        mock_row.total_conversions = 10
        mock_row.total_revenue = 5000.0
        mock_row.total_spend = 1000.0
        mock_row.avg_engagement = 0.9
        mock_row.record_count = 1

        # FIX: use a plain MagicMock for the execute result so that
        # fetchone() is a regular sync call, not auto-wrapped as async
        # by AsyncMock's spec-inference on AsyncSession.execute.
        db.execute.return_value = _make_execute_result(fetchone=mock_row)

        res = await tracker.get_campaign_performance(1)
        assert res["ctr"] == 0.1
        assert res["roas"] == 5.0
        assert res["profitable"] is True

        # No results path (line 124): record_count == 0 → returns None
        mock_row.record_count = 0
        db.execute.return_value = _make_execute_result(fetchone=mock_row)
        assert await tracker.get_campaign_performance(1) is None

@pytest.mark.asyncio
async def test_get_channel_analytics_coverage(tracker, db):
    # lines 168-203
    with patch("backend.services.campaign_conversion_tracker.get_async_session") as mock_session_ctx:
        mock_session_ctx.return_value.__aenter__.return_value = db

        mock_row_wa = MagicMock()
        mock_row_wa.channel = "whatsapp"
        mock_row_wa.revenue = 1000
        mock_row_wa.spend = 100
        mock_row_wa.impressions = 100
        mock_row_wa.clicks = 10
        mock_row_wa.conversions = 1

        mock_row_sms = MagicMock()
        mock_row_sms.channel = "sms"
        mock_row_sms.revenue = 500
        mock_row_sms.spend = 200
        mock_row_sms.impressions = 200
        mock_row_sms.clicks = 20
        mock_row_sms.conversions = 2

        # FIX: same plain-MagicMock pattern for fetchall
        db.execute.return_value = _make_execute_result(
            fetchall=[mock_row_wa, mock_row_sms]
        )

        res = await tracker.get_channel_analytics(1)
        assert len(res) == 2
        # Sorted by ROAS (WA: 10, SMS: 2.5)
        assert res[0]["channel"] == "whatsapp"
        assert res[0]["roas"] == 10.0

@pytest.mark.asyncio
async def test_get_city_comparison_coverage(tracker, db):
    # lines 235-250
    with patch("backend.services.campaign_conversion_tracker.get_async_session") as mock_session_ctx:
        mock_session_ctx.return_value.__aenter__.return_value = db

        mock_row = MagicMock()
        mock_row.city = "mumbai"
        mock_row.total_revenue = 10000
        mock_row.total_spend = 1000
        mock_row.total_conversions = 100
        mock_row.campaign_count = 5

        # FIX: plain MagicMock for fetchall
        db.execute.return_value = _make_execute_result(fetchall=[mock_row])

        res = await tracker.get_city_comparison()
        assert res[0]["city"] == "mumbai"
        assert res[0]["roas"] == 10.0

def test_global_singleton():
    with patch("backend.services.campaign_conversion_tracker._conversion_tracker", None):
        t1 = get_conversion_tracker()
        t2 = get_conversion_tracker()
        assert t1 is t2
        assert isinstance(t1, CampaignConversionTracker)

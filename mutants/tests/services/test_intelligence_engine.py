import pytest
import sys
from unittest.mock import MagicMock, AsyncMock, patch

sys.modules["langgraph_checkpoint_postgres"] = MagicMock()
sys.modules["langgraph.checkpoint.postgres"] = MagicMock()
from backend.services.intelligence_engine import (
    IntelligenceEngine,
    get_intelligence_engine,
)


@pytest.fixture
def intelligence_engine():
    with patch("backend.services.intelligence_engine.get_settings"), patch(
        "backend.services.intelligence_engine.get_redis_client"
    ), patch(
        "backend.services.intelligence_engine.chaos_controller"
    ) as mock_chaos, patch(
        "backend.services.intelligence_engine.firewall"
    ) as mock_firewall, patch(
        "backend.services.intelligence_engine.shield"
    ) as mock_shield, patch(
        "backend.services.intelligence_engine.shadow_manager"
    ) as mock_shadow, patch(
        "backend.services.intelligence_engine.quality_judge"
    ) as mock_judge:
        # Configure default positive behaviors for mocks
        mock_chaos.apply_chaos = AsyncMock(side_effect=lambda ctx: ctx)
        mock_firewall.validate_transition = AsyncMock(
            side_effect=lambda src, dst, ctx: ctx
        )
        mock_shield.scan_input = AsyncMock(
            return_value={"blocked": False, "risk_score": 0.01}
        )

        # Simplify shadow manager: return a fixed prediction dict
        mock_shadow.execute_shadow = AsyncMock(
            return_value={
                "roi": 3.5,
                "confidence": 0.85,
                "strategy": "Mock Strategy",
                "reasoning": "Mock logic",
            }
        )


@pytest.fixture
def intelligence_engine():
    with patch("backend.services.intelligence_engine.get_settings"), patch(
        "backend.services.intelligence_engine.get_redis_client"
    ), patch(
        "backend.services.intelligence_engine.chaos_controller"
    ) as mock_chaos, patch(
        "backend.services.intelligence_engine.firewall"
    ) as mock_firewall, patch(
        "backend.services.intelligence_engine.shield"
    ) as mock_shield, patch(
        "backend.services.intelligence_engine.shadow_manager"
    ) as mock_shadow, patch(
        "backend.services.intelligence_engine.quality_judge"
    ) as mock_judge:
        # Configure default positive behaviors for mocks
        mock_chaos.apply_chaos = AsyncMock(side_effect=lambda ctx: ctx)
        mock_firewall.validate_transition = AsyncMock(
            side_effect=lambda src, dst, ctx: ctx
        )
        mock_shield.scan_input = AsyncMock(
            return_value={"blocked": False, "risk_score": 0.01}
        )

        # Simplify shadow manager: return a fixed prediction dict
        mock_shadow.execute_shadow = AsyncMock(
            return_value={
                "roi": 3.5,
                "confidence": 0.85,
                "strategy": "Mock Strategy",
                "reasoning": "Mock logic",
            }
        )

        # Quality judge mock
        mock_judge.grade_output = AsyncMock(
            return_value={"status": "PASS", "overall_score": 0.9, "feedback": "Perfect"}
        )

        yield IntelligenceEngine()


@pytest.fixture
def mock_db():
    mock_session = AsyncMock()
    mock_cm = MagicMock()
    mock_cm.__aenter__.return_value = mock_session
    mock_cm.__aexit__.return_value = None

    with patch(
        "backend.services.intelligence_engine.get_async_session", return_value=mock_cm
    ):
        yield mock_session


@pytest.mark.asyncio
async def test_refresh_performance_matrix(intelligence_engine, mock_db):
    # Mock row data returned by SQLAlchemy execution
    mock_row = MagicMock()
    mock_row.city = "Jaipur"
    mock_row.festival = "Diwali"
    mock_row.business_type = "Retail"
    mock_row.avg_roi = 2.5
    mock_row.sample_size = 10

    # SQLAlchemy execute result is iterable
    mock_db.execute.return_value = [mock_row]

    with patch("backend.services.intelligence_engine.select") as mock_select, patch(
        "backend.services.intelligence_engine.func"
    ) as mock_func:
        # Ensure models have __name__ to avoid SQLAlchemy errors
        with patch(
            "backend.services.intelligence_engine.CampaignRun"
        ) as MockRun, patch(
            "backend.services.intelligence_engine.IntelligenceCache"
        ) as MockCache:
            MockRun.__name__ = "CampaignRun"
            MockCache.__name__ = "IntelligenceCache"

            await intelligence_engine.refresh_performance_matrix()

    mock_db.execute.assert_called_once()
    mock_db.merge.assert_called_once()
    mock_db.commit.assert_called_once()

    # Verify the data structure in merge call
    MockCache.assert_called_once()
    args, kwargs = MockCache.call_args
    assert kwargs["key"] == "performance_matrix"
    assert kwargs["data"]["jaipur_diwali_retail"]["avg_roi"] == 2.5


@pytest.mark.asyncio
async def test_get_historical_benchmark_success(intelligence_engine, mock_db):
    mock_cache = MagicMock()
    mock_cache.data = {"jaipur_diwali_retail": {"avg_roi": 2.5, "n": 10}}
    mock_db.get.return_value = mock_cache

    with patch("backend.services.intelligence_engine.IntelligenceCache") as MockCache:
        MockCache.__name__ = "IntelligenceCache"
        benchmark = await intelligence_engine.get_historical_benchmark(
            "Jaipur", "Diwali", "Retail"
        )

    assert benchmark["avg_roi"] == 2.5
    assert benchmark["n"] == 10


@pytest.mark.asyncio
async def test_get_historical_benchmark_miss(intelligence_engine, mock_db):
    mock_db.get.return_value = None

    with patch("backend.services.intelligence_engine.IntelligenceCache") as MockCache:
        MockCache.__name__ = "IntelligenceCache"
        benchmark = await intelligence_engine.get_historical_benchmark(
            "Jaipur", "Diwali", "Retail"
        )

    assert benchmark is None


@pytest.mark.asyncio
async def test_get_cultural_recommendation_hit(intelligence_engine, mock_db):
    mock_cache = MagicMock()
    mock_cache.data = {
        "diwali": {
            "jaipur": {
                "retail": {"optimal_days_before": 5, "optimal_hour": 19, "uplift": 2.0}
            }
        }
    }
    mock_db.get.return_value = mock_cache

    with patch("backend.services.intelligence_engine.IntelligenceCache") as MockCache:
        MockCache.__name__ = "IntelligenceCache"
        rec = await intelligence_engine.get_cultural_recommendation(
            "Jaipur", "Diwali", "Retail"
        )

    assert rec["optimal_days_before"] == 5
    assert rec["optimal_hour"] == 19
    assert rec["uplift_multiplier"] == 2.0
    assert rec["is_fallback"] is False


@pytest.mark.asyncio
async def test_get_cultural_recommendation_miss_fallback(intelligence_engine, mock_db):
    mock_db.get.return_value = None

    with patch("backend.services.intelligence_engine.IntelligenceCache") as MockCache:
        MockCache.__name__ = "IntelligenceCache"
        rec = await intelligence_engine.get_cultural_recommendation(
            "Jaipur", "Diwali", "Retail"
        )

    assert rec["is_fallback"] is True
    assert rec["optimal_days_before"] == 3


@pytest.mark.asyncio
async def test_get_market_benchmarks_hit(intelligence_engine):
    bench = await intelligence_engine.get_market_benchmarks("Jaipur", "Jewelry")
    assert bench["roi"] == 2.4
    assert bench["is_generic"] is False


@pytest.mark.asyncio
async def test_get_market_benchmarks_miss(intelligence_engine):
    bench = await intelligence_engine.get_market_benchmarks("Unknown", "Unknown")
    assert bench["roi"] == 1.5
    assert bench["is_generic"] is True


@pytest.mark.asyncio
async def test_predict_campaign_performance(intelligence_engine):
    # Mock the internal methods to avoid deeper session mocking
    intelligence_engine.get_historical_benchmark = AsyncMock(
        return_value={"avg_roi": 3.0}
    )
    intelligence_engine.get_cultural_recommendation = AsyncMock(
        return_value={
            "uplift_multiplier": 2.0,
            "is_fallback": False,
            "optimal_hour": 19,
            "optimal_days_before": 5,
        }
    )
    intelligence_engine.get_market_benchmarks = AsyncMock(
        return_value={
            "roi": 2.5,
            "is_generic": False,
            "open_rate": 0.3,
            "conv_rate": 0.05,
        }
    )

    params = {"city": "Jaipur", "festival": "Diwali", "business_type": "Retail"}
    prediction = await intelligence_engine.predict_campaign_performance(params)

    # Updated formula logic output handles random.uniform(-0.1, 0.2) and shadow logic
    assert 1.0 <= prediction["predicted_roi"] <= 6.0
    assert prediction["confidence"] == pytest.approx(
        0.85
    )  # 0.5 + 0.2 + 0.15 + 0.0 (no market factor in 2026 baseline)
    assert prediction["recommendations"]["action"] == "Proceed"


@pytest.mark.asyncio
async def test_record_actual_performance(intelligence_engine, mock_db):
    with patch("backend.services.intelligence_engine.CampaignEngagement") as MockEng:
        MockEng.__name__ = "CampaignEngagement"
        await intelligence_engine.record_actual_performance(123, 3.5)

    mock_db.add.assert_called_once()
    mock_db.commit.assert_called_once()

    engagement = mock_db.add.call_args[0][0]
    # Since we patched CampaignEngagement, engagement is a mock object
    # But it was initialized with these values
    MockEng.assert_called_once()
    args, kwargs = MockEng.call_args
    assert kwargs["campaign_id"] == 123
    assert kwargs["value"] == 3.5


def test_get_intelligence_engine():
    # Reset the singleton for testing
    import backend.services.intelligence_engine

    backend.services.intelligence_engine._intelligence_engine = None

    engine1 = get_intelligence_engine()
    engine2 = get_intelligence_engine()
    assert engine1 is engine2

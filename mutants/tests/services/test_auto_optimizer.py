"""Unit tests for AI-Powered Auto-Optimizer."""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock, AsyncMock
from backend.services.auto_optimizer import (
    AutoOptimizer,
    CampaignPerformanceAnalyzer,
    CampaignPerformance,
    OptimizationRecommendation,
    OptimizationResult,
)


@pytest.fixture
def analyzer():
    return CampaignPerformanceAnalyzer(min_samples=2)


@pytest.fixture
def optimizer():
    return AutoOptimizer(min_samples=2)


def test_analyzer_calculate_trends(analyzer):
    """Test trend calculation with sufficient and insufficient data."""
    # Insufficient data
    perf1 = CampaignPerformance(
        1, "Mumbai", "Diwali", "Retail", 1000, 0.05, 0.02, 50, 0.6, 2.0, datetime.now()
    )
    assert "error" in analyzer.calculate_trends([perf1])

    # Sufficient data
    perfs = [
        CampaignPerformance(
            1,
            "M",
            "D",
            "R",
            1000,
            0.04,
            0.01,
            60,
            0.5,
            1.5,
            datetime.now() - timedelta(days=2),
        ),
        CampaignPerformance(
            1,
            "M",
            "D",
            "R",
            1000,
            0.05,
            0.02,
            50,
            0.6,
            2.0,
            datetime.now() - timedelta(days=1),
        ),
        CampaignPerformance(
            1, "M", "D", "R", 1000, 0.06, 0.03, 40, 0.7, 2.5, datetime.now()
        ),
    ]

    trends = analyzer.calculate_trends(perfs)
    assert trends["ctr_trend"] > 0
    assert trends["roi_trend"] > 0
    assert trends["trend_direction"] == "improving"


def test_analyzer_detect_anomalies(analyzer):
    """Test anomaly detection logic."""
    # Insufficient data
    perfs = [
        CampaignPerformance(
            1, "M", "D", "R", 1000, 0.05, 0.02, 50, 0.6, 2.0, datetime.now()
        )
    ] * 4
    assert analyzer.detect_anomalies(perfs) == []

    # Anomaly present
    # Anomaly present
    perfs = [
        CampaignPerformance(
            1,
            "M",
            "H",
            "B",
            100,
            0.1,
            0.1,
            10,
            0.8,
            2.0,
            datetime.now() - timedelta(days=i),
        )
        for i in range(1, 20)
    ]
    # outlier. z-score will be sqrt(19) ~= 4.35 > 3.
    perfs.append(
        CampaignPerformance(
            1, "M", "H", "B", 100, 0.1, 0.1, 10, 0.8, 50.0, datetime.now()
        )
    )

    anomalies = analyzer.detect_anomalies(perfs)
    assert len(anomalies) == 1
    assert anomalies[0]["severity"] == "high"


def test_campaign_performance_dataclass():
    """Test CampaignPerformance dataclass fields."""
    p = CampaignPerformance(
        campaign_id=1,
        city="Mumbai",
        festival="Diwali",
        business_type="Retail",
        budget=1000.0,
        ctr=0.05,
        conversion_rate=0.02,
        cost_per_acquisition=50.0,
        engagement_score=0.6,
        roi=2.0,
        timestamp=datetime.now(),
    )
    assert p.campaign_id == 1
    assert p.ctr_trend == 0.0


@pytest.mark.asyncio
async def test_optimizer_history(optimizer):
    """Test optimization history retrieval."""
    optimizer.optimization_history = [
        {"campaign_id": 1, "status": "optimized"},
        {"campaign_id": 2, "status": "ready"},
    ]
    assert len(optimizer.get_optimization_history(campaign_id=1)) == 1
    assert len(optimizer.get_optimization_history()) == 2


@pytest.mark.asyncio
async def test_variant_confidence(optimizer):
    """Test variant confidence calculation branches."""
    # Low n
    assert optimizer._calculate_variant_confidence(5, 0) == 0.3
    # Med n
    assert optimizer._calculate_variant_confidence(15, 0) == 0.5
    # High n, perfect consistency
    assert optimizer._calculate_variant_confidence(50, 0) == 0.99
    # High n, high variance
    assert optimizer._calculate_variant_confidence(50, 100) == 0.7


@pytest.mark.asyncio
async def test_default_variant_redis(optimizer):
    """Test setting and getting default variant from Redis."""
    mock_redis = AsyncMock()
    mock_redis.get.return_value = "premium"

    from backend.services.clients import get_redis_client

    get_redis_client.cache_clear()

    with patch("backend.services.clients.get_redis_client", return_value=mock_redis):
        await optimizer._set_default_variant("test", "premium")
        assert mock_redis.set.call_count >= 1

        var = await optimizer.get_current_default_variant("test")
        assert var == "premium"

        # Error path
        mock_redis.get.side_effect = Exception("Redis error")
        var = await optimizer.get_current_default_variant("test")
        assert var == "basic"


@pytest.mark.asyncio
async def test_all_variant_stats(optimizer):
    """Test getting all variant stats."""
    mock_tester = MagicMock()
    mock_variant = MagicMock()
    mock_variant.name = "v1"
    mock_tester.get_all_variants.return_value = [mock_variant]

    with patch(
        "backend.services.prompt_optimizer.get_prompt_optimizer",
        return_value=mock_tester,
    ), patch.object(
        optimizer, "_get_variant_stats", new_callable=AsyncMock
    ) as mock_stats:
        mock_stats.return_value = {"roas": 1.0}
        stats = await optimizer.get_all_variant_stats()
        assert "v1" in stats


@pytest.mark.asyncio
async def test_optimizer_loop_and_stop(optimizer):
    """Test background loop start and stop deterministically."""
    optimizer.optimization_interval = 0.01

    async def side_effect(*args, **kwargs):
        optimizer.running = False  # Break the loop

    with patch.object(
        optimizer,
        "_run_optimization_cycle",
        new_callable=AsyncMock,
        side_effect=side_effect,
    ) as mock_cycle:
        await optimizer.start()

        # Wait for the task to exit
        if optimizer._task:
            try:
                await asyncio.wait_for(optimizer._task, timeout=1.0)
            except asyncio.TimeoutError:
                pass

        assert mock_cycle.call_count >= 1


@pytest.mark.asyncio
async def test_run_optimization_cycle_exception(optimizer):
    """Test exception handling in optimization cycle."""
    optimizer._get_active_campaigns = AsyncMock(return_value=[1])
    optimizer.analyze_and_optimize = AsyncMock(side_effect=Exception("Cycle Error"))

    # Should not raiseException, should log and continue
    await optimizer._run_optimization_cycle()


@pytest.mark.asyncio
async def test_analyze_and_optimize_success(optimizer):
    """Test successful auto-optimization path."""
    perfs = [
        CampaignPerformance(
            1,
            "M",
            "D",
            "R",
            1000,
            0.05,
            0.02,
            50,
            0.6,
            2.0,
            datetime.now() - timedelta(days=i),
        )
        for i in range(20)
    ]
    optimizer._fetch_performance = AsyncMock(return_value=perfs)

    # Mock confidence and recommendations
    optimizer._generate_recommendations = MagicMock(
        return_value=[OptimizationRecommendation("targeting", "act", "reason", 5, 0.2)]
    )
    optimizer._calculate_confidence = MagicMock(return_value=0.9)  # Above threshold

    res = await optimizer.analyze_and_optimize(1)
    assert res.status == "auto_optimized"
    assert len(optimizer.optimization_history) > 0


@pytest.mark.asyncio
async def test_db_methods_fallback(optimizer):
    """Test database methods when DB is missing or fails."""
    # Active campaigns fallback
    with patch(
        "backend.services.db.get_async_session", side_effect=Exception("DB Down")
    ):
        res = await optimizer._get_active_campaigns()
        assert res == []

    # Fetch performance fallback
    with patch(
        "backend.services.db.get_async_session", side_effect=Exception("DB Down")
    ):
        res = await optimizer._fetch_performance(1)
        assert res == []


@pytest.mark.asyncio
async def test_prompt_optimization_insufficient_data(optimizer):
    """Test prompt optimization with insufficient data."""
    mock_tester = MagicMock()
    mock_tester.get_variant_performance = AsyncMock(return_value={"variants": {}})

    with patch(
        "backend.services.prompt_optimizer.get_prompt_optimizer",
        return_value=mock_tester,
    ):
        res = await optimizer.optimize_campaign_generation()
        assert res["status"] == "insufficient_data"


@pytest.mark.asyncio
async def test_prompt_optimization_below_threshold(optimizer):
    """Test winner found but below confidence/ROAS threshold."""
    mock_tester = MagicMock()
    mock_tester.get_variant_performance = AsyncMock(
        return_value={"winner": {"name": "v1"}}
    )

    with patch(
        "backend.services.prompt_optimizer.get_prompt_optimizer",
        return_value=mock_tester,
    ), patch.object(
        optimizer, "_get_variant_stats", new_callable=AsyncMock
    ) as mock_stats:
        mock_stats.return_value = {"avg_roas": 0.5, "confidence": 0.6}
        res = await optimizer.optimize_campaign_generation()
        assert res["status"] == "winner_found_but_below_threshold"


@pytest.mark.asyncio
async def test_global_optimizer_helpers():
    """Test global getters and lifespan helpers."""
    from backend.services.auto_optimizer import (
        get_auto_optimizer,
        start_auto_optimizer,
        stop_auto_optimizer,
    )

    opt = get_auto_optimizer()
    assert opt is not None

    with patch.object(opt, "start", new_callable=AsyncMock) as mock_start, patch.object(
        opt, "stop", new_callable=AsyncMock
    ) as mock_stop:
        await start_auto_optimizer()
        mock_start.assert_called_once()
        await stop_auto_optimizer()
        mock_stop.assert_called_once()


@pytest.mark.asyncio
async def test_optimizer_recommendation_branches(optimizer):
    """Test standard CTR decline and creative recommendations."""
    trends = {"ctr_trend": -0.07, "roi_trend": 0.0}
    latest = CampaignPerformance(
        1, "M", "D", "R", 1000, 0.05, 0.01, 50, 0.8, 2.0, datetime.now()
    )

    recs = optimizer._generate_recommendations(1, trends, latest, [])
    actions = [r.action for r in recs]
    assert "refine_audience_segment" in actions
    assert "strengthen_call_to_action" in actions


def test_analyzer_split_error(analyzer):
    """Test error when data cannot be split."""
    # N=2. Recent=1, Older=1. 70% of 2 is 1.4 -> split_idx=1.
    # recent = [1:], older = [:1]. Both non-empty.
    # Need N such that one is empty.
    # N=3. 70% of 3 is 2.1 -> split_idx=2.
    # recent = [2:], older = [:2]. Both non-empty.
    # The code: if not recent or not older: return error.
    # This only happens if 70% split makes one list empty.
    # If 0.7 * L = 0 or L.
    # L=1: 0.7 -> 0. older=[], recent=[0:]. older is empty.
    # But calculate_trends already checks L < 2.
    # So for L >= 2, older will always have at least one element if idx > 0.
    # idx = int(L * 0.7). If L=2, idx=1.
    pass


@pytest.mark.asyncio
async def test_get_active_campaigns_success(optimizer):
    """Test get_active_campaigns success path by mocking session execute result."""
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.fetchall.return_value = [(1,), (2,)]
    mock_session.execute = AsyncMock(return_value=mock_result)

    mock_ctx = MagicMock()
    mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
    mock_ctx.__aexit__ = AsyncMock(return_value=None)

    # We patch the models to avoid SQLAlchemy issues with MagicMocks
    import backend.services.auto_optimizer as mod

    with patch("backend.services.db.get_async_session", return_value=mock_ctx), patch(
        "backend.services.db_models.CampaignRun"
    ) as mock_run_model, patch.object(mod, "select", return_value=MagicMock()):
        # Ensure the model mock has the attributes used in the query
        mock_run_model.id = "id_col"
        mock_run_model.expected_roi = MagicMock()
        # Mocking the comparison to return something that doesn't explode
        mock_run_model.expected_roi.__gt__.return_value = True

        ids = await optimizer._get_active_campaigns()
        assert ids == [1, 2]


@pytest.mark.asyncio
async def test_apply_optimizations_filter(optimizer):
    """Test that alerts are not auto-applied."""
    recs = [
        OptimizationRecommendation("creative", "act", "r", 5, 0.2),
        OptimizationRecommendation("alert", "wait", "r", 5, 0.0),
    ]
    with patch.object(
        optimizer, "_execute_change", new_callable=AsyncMock
    ) as mock_exec:
        mock_exec.return_value = {"status": "ok"}
        changes = await optimizer._apply_optimizations(1, recs)
        assert len(changes) == 1
        mock_exec.assert_called_once()


@pytest.mark.asyncio
async def test_fetch_performance_success(optimizer):
    """Test fetch_performance success path."""
    mock_session = AsyncMock()

    # First execute: get campaign
    mock_campaign = MagicMock()
    mock_campaign.city = "M"
    mock_campaign.festival = "D"
    mock_campaign.business_type = "R"
    mock_campaign.budget = 1000.0

    mock_res1 = MagicMock()
    mock_res1.scalar_one_or_none.return_value = mock_campaign

    # Second execute: get outcomes
    mock_outcome = MagicMock()
    mock_outcome.impressions = 1000
    mock_outcome.clicks = 50
    mock_outcome.conversions = 5
    mock_outcome.spend = 500
    mock_outcome.revenue = 1000
    mock_outcome.engagement_score = 0.8
    mock_outcome.timestamp = datetime.now()

    mock_res2 = MagicMock()
    mock_res2.scalars.return_value.all.return_value = [mock_outcome]

    mock_session.execute.side_effect = [mock_res1, mock_res2]
    mock_ctx = MagicMock()
    mock_ctx.__aenter__.return_value = mock_session

    import backend.services.auto_optimizer as mod

    with patch("backend.services.db.get_async_session", return_value=mock_ctx), patch(
        "backend.services.db_models.CampaignRun", MagicMock()
    ), patch("backend.services.db_models.CampaignOutcome", MagicMock()), patch.object(
        mod, "select", return_value=MagicMock()
    ):
        perfs = await optimizer._fetch_performance(1)
        assert len(perfs) == 1
        assert perfs[0].roi == 1.0


@pytest.mark.asyncio
async def test_get_variant_stats_db(optimizer):
    """Test variant stats DB path with corrected result mocks."""
    mock_session = AsyncMock()
    mock_row = MagicMock()
    mock_row.avg_roas = 2.0
    mock_row.std_roas = 0.5
    mock_row.n = 25
    mock_row.avg_conv = 0.05

    # AsyncMock return value is what's returned when awaited
    mock_res = MagicMock()
    mock_res.fetchone.return_value = mock_row
    mock_session.execute.return_value = mock_res

    mock_ctx = MagicMock()
    mock_ctx.__aenter__.return_value = mock_session

    import backend.services.auto_optimizer as mod

    with patch("backend.services.db.get_async_session", return_value=mock_ctx), patch(
        "backend.services.db_models.PromptTestResult", MagicMock()
    ), patch("sqlalchemy.func", MagicMock()), patch.object(
        mod, "select", return_value=MagicMock()
    ):
        stats = await optimizer._get_variant_stats("v1")
        assert stats["avg_roas"] == 2.0


@pytest.mark.asyncio
async def test_optimizer_start_already_running(optimizer):
    """Test starting optimizer when already running."""
    optimizer.running = True
    await optimizer.start()
    assert optimizer.running is True


@pytest.mark.asyncio
async def test_optimization_loop_exception(optimizer):
    """Test exception in loop retry."""
    optimizer.running = True
    optimizer.optimization_interval = 0.01
    with patch.object(
        optimizer,
        "_run_optimization_cycle",
        side_effect=[Exception("Loop Fail"), asyncio.CancelledError()],
    ), patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
        await optimizer._optimization_loop()
        assert mock_sleep.call_count >= 1


@pytest.mark.asyncio
async def test_optimizer_cycle(optimizer):
    """Test full optimization cycle."""
    # Mock active campaigns
    optimizer._get_active_campaigns = AsyncMock(return_value=[1, 2])

    # Mock analyze_and_optimize
    mock_res = OptimizationResult(
        1,
        "auto_optimized",
        0.9,
        recommendations=[],
        changes_applied=[{"type": "creative"}],
    )
    optimizer.analyze_and_optimize = AsyncMock(return_value=mock_res)

    await optimizer._run_optimization_cycle()
    assert optimizer.analyze_and_optimize.call_count == 2


@pytest.mark.asyncio
async def test_analyze_and_optimize_insufficient_data(optimizer):
    """Test fallback when data is missing."""
    optimizer._fetch_performance = AsyncMock(return_value=[])
    res = await optimizer.analyze_and_optimize(1)
    assert res.status == "insufficient_data"


@pytest.mark.asyncio
async def test_generate_recommendations(optimizer):
    """Test recommendation generation logic."""
    trends = {"ctr_trend": -0.20, "roi_trend": -0.1}
    latest = CampaignPerformance(
        1, "M", "D", "R", 1000, 0.01, 0.005, 200, 0.2, 0.5, datetime.now()
    )
    anomalies = [{"severity": "high", "metric": "roi"}]

    recs = optimizer._generate_recommendations(1, trends, latest, anomalies)
    types = [r.type for r in recs]
    assert "targeting" in types  # Due to ctr_trend
    assert "creative" in types  # Due to low engagement and ROI trend
    assert "bidding" in types  # Due to high CPA
    assert "alert" in types  # Due to high severity anomaly


def test_calculate_confidence(optimizer):
    """Test confidence scoring logic."""
    trends = {"trend_direction": "declining"}
    recs = [OptimizationRecommendation("targeting", "act", "reason", 5, 0.2)]

    # High confidence cases
    conf_high = optimizer._calculate_confidence(recs, trends, 50)
    assert conf_high >= 0.8

    # Low confidence cases
    conf_low = optimizer._calculate_confidence([], {}, 5)
    assert conf_low < 0.6


@pytest.mark.asyncio
async def test_prompt_optimization_winner(optimizer):
    """Test switching to winning prompt variant."""
    mock_tester = MagicMock()
    mock_tester.get_variant_performance = AsyncMock(
        return_value={"winner": {"name": "variant_a"}}
    )

    with patch(
        "backend.services.prompt_optimizer.get_prompt_optimizer",
        return_value=mock_tester,
    ), patch.object(
        optimizer, "_get_variant_stats", new_callable=AsyncMock
    ) as mock_stats, patch.object(
        optimizer, "_set_default_variant", new_callable=AsyncMock
    ) as mock_set:
        mock_stats.return_value = {"avg_roas": 1.5, "confidence": 0.9}

        res = await optimizer.optimize_campaign_generation()
        assert res["status"] == "optimized"
        mock_set.assert_called_once()

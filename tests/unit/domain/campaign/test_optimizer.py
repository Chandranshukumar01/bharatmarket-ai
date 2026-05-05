"""Risk-based comprehensive tests for Campaign Optimizer.

Risk Score: 1.05 (Campaign optimization logic)
Focus: Auto-optimization, recommendation generation, background scheduling
"""

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from apps.backend.infrastructure.analytics.auto_optimizer import (
    AutoOptimizer,
    CampaignPerformance,
    OptimizationRecommendation,
    OptimizationResult,
)

# ============================================================================
# A. ANALYSIS AND RECOMMENDATION
# ============================================================================


class TestAnalysisAndRecommendation:
    """CRITICAL: Optimizer must correctly analyze and generate recommendations."""

    @pytest.mark.asyncio
    async def test_insufficient_data(self):
        """
        BEHAVIOR_ID: OPTIMIZER_001
        BEHAVIOR: Must return insufficient_data when samples < min_samples.
        """
        optimizer = AutoOptimizer(min_samples=10)

        with patch.object(optimizer, "_fetch_performance", new_callable=AsyncMock) as mock_fetch:
            # Return only 5 samples, less than 10 required
            mock_fetch.return_value = [MagicMock()] * 5

            result = await optimizer.analyze_and_optimize(campaign_id=123)

        assert result.status == "insufficient_data"
        assert result.confidence == 0.0

    @pytest.mark.asyncio
    async def test_generates_recommendations(self):
        """
        BEHAVIOR_ID: OPTIMIZER_002
        BEHAVIOR: Must generate recommendations if data is sufficient.
        """
        optimizer = AutoOptimizer(min_samples=2)

        with patch.object(optimizer, "_fetch_performance", new_callable=AsyncMock) as mock_fetch:
            perf1 = CampaignPerformance(
                campaign_id=123,
                city="Pune",
                festival="Diwali",
                business_type="Retail",
                budget=1000,
                ctr=0.08,
                conversion_rate=0.04,
                cost_per_acquisition=80,
                engagement_score=0.8,
                roi=2.0,
                timestamp=datetime.now(),
            )
            # Latest has declining CTR and ROI
            perf2 = CampaignPerformance(
                campaign_id=123,
                city="Pune",
                festival="Diwali",
                business_type="Retail",
                budget=1000,
                ctr=0.01,
                conversion_rate=0.01,
                cost_per_acquisition=150,
                engagement_score=0.2,
                roi=0.5,
                timestamp=datetime.now(),
            )
            mock_fetch.return_value = [perf1, perf2]

            # Ensure it doesn't auto-apply by patching confidence or apply
            with patch.object(
                optimizer, "_apply_optimizations", new_callable=AsyncMock
            ) as mock_apply:
                mock_apply.return_value = []
                result = await optimizer.analyze_and_optimize(campaign_id=123)

        assert result is not None
        assert result.status in ("recommendations_ready", "auto_optimized")
        assert len(result.recommendations) > 0


# ============================================================================
# B. AUTO-OPTIMIZATION (CRITICAL)
# ============================================================================


class TestAutoOptimization:
    """HIGH: Optimizer must auto-apply when confidence is high."""

    @pytest.mark.asyncio
    async def test_auto_applies_optimizations(self):
        """
        BEHAVIOR_ID: OPTIMIZER_003
        BEHAVIOR: Must auto-apply changes if confidence >= threshold.
        """
        optimizer = AutoOptimizer(min_samples=2, auto_optimize_threshold=0.5)

        with patch.object(optimizer, "_fetch_performance", new_callable=AsyncMock) as mock_fetch:
            # Create performances with timestamps so they can be sorted
            perfs = []
            for i in range(50):
                m = MagicMock()
                m.timestamp = datetime.fromtimestamp(i)
                m.ctr = 0.05
                m.roi = 1.5
                m.engagement_score = 0.8
                m.cost_per_acquisition = 100.0
                perfs.append(m)
            mock_fetch.return_value = perfs

            with patch.object(optimizer, "_calculate_confidence", return_value=0.9):
                with patch.object(optimizer, "_generate_recommendations") as mock_gen:
                    mock_gen.return_value = [
                        OptimizationRecommendation(
                            type="bidding",
                            action="reduce_bid",
                            reason="High CPA",
                            priority=5,
                            expected_impact=0.1,
                        )
                    ]

                    with patch.object(optimizer, "_apply_optimizations") as mock_apply:
                        mock_apply.return_value = [{"status": "applied"}]

                        result = await optimizer.analyze_and_optimize(campaign_id=123)

        assert result.status == "auto_optimized"
        assert len(result.changes_applied) == 1
        assert result.confidence == 0.9


# ============================================================================
# C. BACKGROUND SCHEDULING
# ============================================================================


class TestBackgroundScheduling:
    """HIGH: Optimizer must run in background."""

    @pytest.mark.asyncio
    async def test_start_and_stop_loop(self):
        """HIGH: Must start and stop correctly."""
        optimizer = AutoOptimizer(optimization_interval=1)

        # Don't actually loop forever, mock the cycle
        with patch.object(optimizer, "_run_optimization_cycle", new_callable=AsyncMock):
            await optimizer.start()
            assert optimizer.running is True
            assert optimizer._task is not None

            await optimizer.stop()
            assert optimizer.running is False

    @pytest.mark.asyncio
    async def test_run_optimization_cycle(self):
        """HIGH: Must process all active campaigns in cycle."""
        optimizer = AutoOptimizer()

        with patch.object(
            optimizer, "_get_active_campaigns", new_callable=AsyncMock
        ) as mock_active:
            mock_active.return_value = [101, 102]

            with patch.object(
                optimizer, "analyze_and_optimize", new_callable=AsyncMock
            ) as mock_analyze:
                mock_analyze.return_value = OptimizationResult(
                    campaign_id=101, status="recommendations_ready", confidence=0.0
                )

                await optimizer._run_optimization_cycle()

                assert mock_analyze.call_count == 2

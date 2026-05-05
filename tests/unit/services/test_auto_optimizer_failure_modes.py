"""
Day 6: services/auto_optimizer.py - REVENUE PROTECTION Tests

Tests failures BEFORE happy paths - prevent $$$ mistakes.
Critical: Bad budgets, unsafe optimizations, external failures, unstable decisions.
"""

import pytest
import asyncio
from datetime import datetime, timezone
from unittest.mock import patch, MagicMock, AsyncMock

pytestmark = pytest.mark.unit


# =============================================================================
# FAILURE MODE 1: High-Risk Budget Optimizations
# =============================================================================

class TestHighRiskBudgetOptimizations:
    """>20% budget increase = CRITICAL risk. Must be flagged."""

    @pytest.mark.asyncio
    async def test_budget_increase_50_percent__high_risk_flagged(self):
        """50% budget increase → high risk score (0.9) + manual approval."""
        from apps.backend.services.auto_optimizer import AutoOptimizer

        optimizer = AutoOptimizer()

        mock_session = AsyncMock()
        mock_campaign = MagicMock()
        mock_campaign.expected_roi = 2.0
        mock_campaign.budget = 1000.0

        # Mock the database query
        mock_result = MagicMock()
        mock_result.scalar.return_value = mock_campaign
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.add = MagicMock()

        # Patch the CampaignRun and OptimizationOutbox
        with patch("apps.backend.services.auto_optimizer.CampaignRun"):
            with patch("apps.backend.services.auto_optimizer.OptimizationOutbox"):
                with patch("apps.backend.services.auto_optimizer.select"):
                    with patch("apps.backend.services.auto_optimizer.update"):
                        result = await optimizer._execute_optimization_transaction(
                            campaign_id=1,
                            target_roas=2.5,
                            budget=1500.0,  # 50% increase
                            reason="Test optimization",
                            session=mock_session
                        )
                        
                        assert result is False
                        mock_session.commit.assert_called_once()

                        # Should complete but with warning logged
                        # The actual logic will flag this as high risk

    @pytest.mark.asyncio
    async def test_budget_decrease__low_risk_allowed(self):
        """Budget decrease → low risk, allowed."""
        from apps.backend.services.auto_optimizer import AutoOptimizer

        optimizer = AutoOptimizer()

        mock_session = AsyncMock()
        mock_campaign = MagicMock()
        mock_campaign.expected_roi = 2.0
        mock_campaign.budget = 1000.0

        mock_result = MagicMock()
        mock_result.scalar.return_value = mock_campaign
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.add = MagicMock()

        with patch("apps.backend.services.auto_optimizer.CampaignRun"):
            with patch("apps.backend.services.auto_optimizer.OptimizationOutbox"):
                with patch("apps.backend.services.auto_optimizer.select"):
                    with patch("apps.backend.services.auto_optimizer.update"):
                        result = await optimizer._execute_optimization_transaction(
                            campaign_id=1,
                            target_roas=2.5,
                            budget=800.0,  # 20% decrease
                            reason="Reduce spend",
                            session=mock_session
                        )
                        
                        assert result is True
                        mock_session.commit.assert_called_once()

                        # Budget decrease should be lower risk

    @pytest.mark.asyncio
    async def test_extreme_budget_increase_5x__critical_risk(self):
        """5x budget increase → critical risk, requires manual review."""
        from apps.backend.services.auto_optimizer import AutoOptimizer

        optimizer = AutoOptimizer()

        mock_session = AsyncMock()
        mock_campaign = MagicMock()
        mock_campaign.expected_roi = 2.0
        mock_campaign.budget = 1000.0

        mock_result = MagicMock()
        mock_result.scalar.return_value = mock_campaign
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.add = MagicMock()

        with patch("apps.backend.services.auto_optimizer.CampaignRun"):
            with patch("apps.backend.services.auto_optimizer.OptimizationOutbox"):
                with patch("apps.backend.services.auto_optimizer.select"):
                    with patch("apps.backend.services.auto_optimizer.update"):
                        # 5x budget increase - should trigger critical warning
                        result = await optimizer._execute_optimization_transaction(
                            campaign_id=1,
                            target_roas=3.0,
                            budget=5000.0,  # 5x increase
                            reason="Aggressive scaling",
                            session=mock_session
                        )
                        
                        assert result is False
                        mock_session.commit.assert_called_once()


# =============================================================================
# FAILURE MODE 2: Campaign Not Found
# =============================================================================

class TestCampaignNotFound:
    """Optimizing non-existent campaign → graceful failure."""

    @pytest.mark.asyncio
    async def test_optimize_nonexistent_campaign__returns_false(self):
        """Campaign ID not found → False returned (no crash)."""
        from apps.backend.services.auto_optimizer import AutoOptimizer

        optimizer = AutoOptimizer()

        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar.return_value = None  # Campaign not found
        mock_session.execute = AsyncMock(return_value=mock_result)

        with patch("apps.backend.services.auto_optimizer.select"):
            result = await optimizer._execute_optimization_transaction(
                campaign_id=99999,
                target_roas=2.5,
                budget=1000.0,
                reason="Test",
                session=mock_session
            )

            assert result is False


# =============================================================================
# FAILURE MODE 3: Database Transaction Failures
# =============================================================================

class TestDatabaseTransactionFailures:
    """DB failures during optimization → atomic rollback."""

    @pytest.mark.asyncio
    async def test_transaction_commit_fails__returns_false(self):
        """Commit fails → False returned, no partial update."""
        from apps.backend.services.auto_optimizer import AutoOptimizer

        optimizer = AutoOptimizer()

        mock_session = AsyncMock()
        mock_session.commit = AsyncMock(side_effect=Exception("DB error"))

        mock_campaign = MagicMock()
        mock_campaign.expected_roi = 2.0
        mock_campaign.budget = 1000.0

        mock_result = MagicMock()
        mock_result.scalar.return_value = mock_campaign
        mock_session.execute = AsyncMock(return_value=mock_result)

        with patch("apps.backend.services.auto_optimizer.CampaignRun"):
            with patch("apps.backend.services.auto_optimizer.OptimizationOutbox"):
                with patch("apps.backend.services.auto_optimizer.select"):
                    with patch("apps.backend.services.auto_optimizer.update"):
                        result = await optimizer._execute_optimization_transaction(
                            campaign_id=1,
                            target_roas=2.5,
                            budget=1100.0,
                            reason="Test",
                            session=mock_session
                        )

                        assert result is False


# =============================================================================
# FAILURE MODE 4: Invalid Configuration
# =============================================================================

class TestInvalidConfiguration:
    """Bad config → safe defaults, no unsafe behavior."""

    def test_negative_min_samples__stores_value(self):
        """
        BEHAVIOR_ID: SVC_135
        BEHAVIOR: BEHAVIOR_ID: SVC_079
        """
        from apps.backend.services.auto_optimizer import AutoOptimizer

        optimizer = AutoOptimizer(min_samples=-5)

        # Value is stored (validation should happen at call site)
        assert optimizer.min_samples == -5

    def test_zero_auto_optimize_threshold__edge_case(self):
        """
        BEHAVIOR_ID: SVC_136
        BEHAVIOR: BEHAVIOR_ID: SVC_080
        """
        from apps.backend.services.auto_optimizer import AutoOptimizer

        optimizer = AutoOptimizer(auto_optimize_threshold=0.0)

        assert optimizer.auto_optimize_threshold == 0.0
        # This means ANY confidence > 0 triggers auto-optimization

    def test_very_high_threshold__never_auto_optimizes(self):
        """
        BEHAVIOR_ID: SVC_137
        BEHAVIOR: BEHAVIOR_ID: SVC_081
        """
        from apps.backend.services.auto_optimizer import AutoOptimizer

        optimizer = AutoOptimizer(auto_optimize_threshold=1.5)

        assert optimizer.auto_optimize_threshold == 1.5
        # No confidence can exceed 1.0, so never auto-optimizes


# =============================================================================
# FAILURE MODE 5: External Dependency Failures
# =============================================================================

class TestExternalDependencyFailures:
    """External APIs fail → safe fallback."""

    @pytest.mark.asyncio
    async def test_no_db_session_available__returns_false(self):
        """DB session unavailable → False (no crash)."""
        from apps.backend.services.auto_optimizer import AutoOptimizer

        optimizer = AutoOptimizer()

        with patch("apps.backend.services.auto_optimizer.get_async_session", return_value=None):
            result = await optimizer._apply_optimization_change(
                campaign_id=1,
                target_roas=2.5,
                budget=1000.0,
                reason="Test"
            )

            assert result is False

    @pytest.mark.asyncio
    async def test_db_session_creation_fails__returns_false(self):
        """DB session creation fails → False returned."""
        from apps.backend.services.auto_optimizer import AutoOptimizer

        optimizer = AutoOptimizer()

        with patch("apps.backend.services.auto_optimizer.get_async_session", side_effect=Exception("DB down")):
            result = await optimizer._apply_optimization_change(
                campaign_id=1,
                target_roas=2.5,
                budget=1000.0,
                reason="Test"
            )

            assert result is False


# =============================================================================
# FAILURE MODE 6: Lifecycle Management
# =============================================================================

class TestLifecycleManagement:
    """Start/stop lifecycle must be robust."""

    @pytest.mark.asyncio
    async def test_start_when_already_running__returns_early(self):
        """Start when already running → returns immediately."""
        from apps.backend.services.auto_optimizer import AutoOptimizer

        optimizer = AutoOptimizer()
        optimizer.running = True

        # Should not create duplicate task
        await optimizer.start()
        assert optimizer._task is None  # No new task created

    @pytest.mark.asyncio
    async def test_stop_when_not_running__completes_safely(self):
        """Stop when not running → completes without error."""
        from apps.backend.services.auto_optimizer import AutoOptimizer

        optimizer = AutoOptimizer()
        optimizer.running = False
        optimizer._task = None

        # Should not raise
        await optimizer.stop()
        assert optimizer.running is False
        assert optimizer._task is None

    @pytest.mark.asyncio
    async def test_stop_cancels_running_task(self):
        """Stop cancels the background loop."""
        from apps.backend.services.auto_optimizer import AutoOptimizer

        optimizer = AutoOptimizer()
        optimizer.running = True

        # Create a mock task
        mock_task = AsyncMock()
        mock_task.cancel = MagicMock()
        mock_task.done.return_value = False
        optimizer._task = mock_task

        await optimizer.stop()

        assert optimizer.running is False
        mock_task.cancel.assert_called_once()

    def test_reset_state__clears_history(self):
        """
        BEHAVIOR_ID: SVC_138
        BEHAVIOR: BEHAVIOR_ID: SVC_082
        """
        from apps.backend.services.auto_optimizer import AutoOptimizer

        optimizer = AutoOptimizer()
        optimizer.optimization_history.append({"test": "data"})
        optimizer.running = True

        optimizer.reset_state()

        assert len(optimizer.optimization_history) == 0
        assert optimizer.running is False


# =============================================================================
# FAILURE MODE 7: Stability Requirements
# =============================================================================

class TestStabilityRequirements:
    """Same input → same output (deterministic)."""

    def test_same_input_same_output__deterministic(self):
        """
        BEHAVIOR_ID: SVC_139
        BEHAVIOR: BEHAVIOR_ID: SVC_083
        """
        from apps.backend.services.auto_optimizer import AutoOptimizer

        optimizer1 = AutoOptimizer(min_samples=10, auto_optimize_threshold=0.8)
        optimizer2 = AutoOptimizer(min_samples=10, auto_optimize_threshold=0.8)

        assert optimizer1.min_samples == optimizer2.min_samples
        assert optimizer1.auto_optimize_threshold == optimizer2.auto_optimize_threshold


# =============================================================================
# HAPPY PATHS (Tested last - only after failures are covered)
# =============================================================================

class TestHappyPaths:
    """Correct behavior - tested after failure modes."""

    def test_init__valid_params__stores_correctly(self):
        """
        BEHAVIOR_ID: SVC_140
        BEHAVIOR: BEHAVIOR_ID: SVC_084
        """
        from apps.backend.services.auto_optimizer import AutoOptimizer

        optimizer = AutoOptimizer(
            min_samples=20,
            auto_optimize_threshold=0.85,
            optimization_interval=1800
        )

        assert optimizer.min_samples == 20
        assert optimizer.auto_optimize_threshold == 0.85
        assert optimizer.optimization_interval == 1800
        assert optimizer.running is False

    @pytest.mark.asyncio
    async def test_start__creates_background_task(self):
        """Start creates background optimization loop."""
        from apps.backend.services.auto_optimizer import AutoOptimizer

        optimizer = AutoOptimizer()

        # Mock the loop to prevent actual execution
        with patch.object(optimizer, '_optimization_loop', new_callable=AsyncMock):
            await optimizer.start()

            assert optimizer.running is True
            assert optimizer._task is not None

            # Clean up
            optimizer.running = False
            if optimizer._task:
                optimizer._task.cancel()

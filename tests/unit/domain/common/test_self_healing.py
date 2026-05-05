"""Risk-based comprehensive tests for Self-Healing Manager (AIOps).

Risk Score: 0.95 (AIOps brain logic - highest real-world failure impact)
Focus: Recovery loops, circuit breakers, fallback logic, cascading failures, memory healing
"""

import pytest
import asyncio
import gc
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch, call
from hypothesis import given, strategies as st

from apps.backend.infrastructure.common.self_healing import (
    CONFIDENCE_HIGH,
    CONFIDENCE_MEDIUM,
    CONFIDENCE_LOW,
    CircuitBreakerState,
    ConfidenceMonitor,
    HierarchicalFallbackManager,
    RemediationPolicy,
    SelfHealingManager,
    get_self_healing,
)


# ============================================================================
# A. CONFIDENCE MONITOR
# ============================================================================

class TestConfidenceMonitor:
    """CRITICAL: Must track and detect confidence degradation."""

    def test_initializes_empty(self):
        """
        BEHAVIOR_ID: SELF_001
        BEHAVIOR: Must initialize with empty scores.
        """
        monitor = ConfidenceMonitor()
        assert monitor.scores == []
        assert monitor.get_average() == 1.0

    def test_adds_scores(self):
        """
        BEHAVIOR_ID: SELF_002
        BEHAVIOR: Must add confidence scores.
        """
        monitor = ConfidenceMonitor()
        monitor.add_score(0.9)
        monitor.add_score(0.85)
        assert len(monitor.scores) == 2

    def test_maintains_window_size(self):
        """
        BEHAVIOR_ID: SELF_003
        BEHAVIOR: Must maintain max window size.
        """
        monitor = ConfidenceMonitor(window_size=5)
        for i in range(10):
            monitor.add_score(0.8)
        assert len(monitor.scores) == 5

    def test_calculates_average(self):
        """
        BEHAVIOR_ID: SELF_004
        BEHAVIOR: Must calculate average confidence.
        """
        monitor = ConfidenceMonitor()
        monitor.add_score(0.9)
        monitor.add_score(0.8)
        monitor.add_score(0.7)
        assert monitor.get_average() == pytest.approx(0.8)

    def test_detects_degradation(self):
        """
        BEHAVIOR_ID: SELF_005
        BEHAVIOR: Must detect confidence degradation.
        """
        monitor = ConfidenceMonitor()
        # First half high scores
        for _ in range(10):
            monitor.add_score(0.9)
        # Second half low scores
        for _ in range(10):
            monitor.add_score(0.7)

        assert monitor.is_degrading() is True

    def test_no_degradation_when_stable(self):
        """
        BEHAVIOR_ID: SELF_006
        BEHAVIOR: Must not detect degradation when stable.
        """
        monitor = ConfidenceMonitor()
        for _ in range(20):
            monitor.add_score(0.85)

        assert monitor.is_degrading() is False

    def test_classifies_high_confidence(self):
        """
        BEHAVIOR_ID: SELF_007
        BEHAVIOR: Must classify high confidence correctly.
        """
        monitor = ConfidenceMonitor()
        assert monitor.get_classification(0.95) == "high"

    def test_classifies_medium_confidence(self):
        """
        BEHAVIOR_ID: SELF_008
        BEHAVIOR: Must classify medium confidence correctly.
        """
        monitor = ConfidenceMonitor()
        assert monitor.get_classification(0.80) == "medium"

    def test_classifies_low_confidence(self):
        """
        BEHAVIOR_ID: SELF_009
        BEHAVIOR: Must classify low confidence correctly.
        """
        monitor = ConfidenceMonitor()
        assert monitor.get_classification(0.60) == "low"

    def test_classifies_critical_confidence(self):
        """
        BEHAVIOR_ID: SELF_010
        BEHAVIOR: Must classify critical confidence correctly.
        """
        monitor = ConfidenceMonitor()
        assert monitor.get_classification(0.40) == "critical"

    def test_insufficient_data_for_degradation(self):
        """
        BEHAVIOR_ID: SELF_011
        BEHAVIOR: Must require minimum data for degradation detection.
        """
        monitor = ConfidenceMonitor()
        for _ in range(5):
            monitor.add_score(0.5)
        assert monitor.is_degrading() is False


# ============================================================================
# B. CIRCUIT BREAKER STATES
# ============================================================================

class TestCircuitBreakerStates:
    """HIGH: Circuit breaker states must be correctly defined."""

    def test_states_defined(self):
        """
        BEHAVIOR_ID: SELF_012
        BEHAVIOR: Must have all circuit breaker states.
        """
        assert CircuitBreakerState.CLOSED.value == "closed"
        assert CircuitBreakerState.OPEN.value == "open"
        assert CircuitBreakerState.HALF_OPEN.value == "half_open"


# ============================================================================
# C. HIERARCHICAL FALLBACK MANAGER
# ============================================================================

class TestHierarchicalFallbackManager:
    """CRITICAL: Must manage fallback chain correctly."""

    def test_fallback_chain_defined(self):
        """
        BEHAVIOR_ID: SELF_013
        BEHAVIOR: Must have fallback chain defined.
        """
        manager = HierarchicalFallbackManager()
        assert len(manager.FALLBACK_CHAIN) == 3
        assert manager.FALLBACK_CHAIN[0]["name"] == "primary"
        assert manager.FALLBACK_CHAIN[1]["name"] == "secondary"
        assert manager.FALLBACK_CHAIN[2]["name"] == "tertiary"

    def test_initializes_at_primary(self):
        """
        BEHAVIOR_ID: SELF_014
        BEHAVIOR: Must start at primary level.
        """
        manager = HierarchicalFallbackManager()
        assert manager.current_level == 0
        assert manager.get_current_provider()["name"] == "primary"

    def test_reports_success(self):
        """
        BEHAVIOR_ID: SELF_015
        BEHAVIOR: Success must reduce failure count.
        """
        manager = HierarchicalFallbackManager()
        manager.failure_counts["primary"] = 3
        manager.report_success("primary")
        assert manager.failure_counts["primary"] == 2

    def test_reports_failure(self):
        """
        BEHAVIOR_ID: SELF_016
        BEHAVIOR: Failure must increment count.
        """
        manager = HierarchicalFallbackManager()
        result = manager.report_failure("primary")
        assert manager.failure_counts["primary"] == 1
        assert result is False  # Below threshold

    def test_opens_circuit_at_threshold(self):
        """
        BEHAVIOR_ID: SELF_017
        BEHAVIOR: Must open circuit at failure threshold.
        """
        manager = HierarchicalFallbackManager()
        manager.failure_threshold = 3

        manager.report_failure("primary")
        manager.report_failure("primary")
        result = manager.report_failure("primary")

        assert result is True  # Should fallback
        assert manager.circuit_states["primary"] == CircuitBreakerState.OPEN

    def test_should_fallback_on_low_confidence(self):
        """
        BEHAVIOR_ID: SELF_018
        BEHAVIOR: Must fallback when confidence is low.
        """
        manager = HierarchicalFallbackManager()
        assert manager.should_fallback(0.40) is True

    def test_should_fallback_on_open_circuit(self):
        """
        BEHAVIOR_ID: SELF_019
        BEHAVIOR: Must fallback when circuit is open.
        """
        manager = HierarchicalFallbackManager()
        manager.circuit_states["primary"] = CircuitBreakerState.OPEN
        assert manager.should_fallback(0.90) is True

    def test_fallback_advances_level(self):
        """
        BEHAVIOR_ID: SELF_020
        BEHAVIOR: Fallback must advance to next level.
        """
        manager = HierarchicalFallbackManager()
        old_provider = manager.get_current_provider()

        result = manager.fallback()

        assert manager.current_level == 1
        assert result["name"] == "secondary"
        assert result != old_provider

    def test_fallback_returns_none_at_end(self):
        """
        BEHAVIOR_ID: SELF_021
        BEHAVIOR: Must return None when no more levels.
        """
        manager = HierarchicalFallbackManager()
        manager.current_level = 2  # At tertiary

        result = manager.fallback()

        assert result is None

    def test_reset_circuit_restores_primary(self):
        """
        BEHAVIOR_ID: SELF_022
        BEHAVIOR: Reset must restore primary when resetting primary.
        """
        manager = HierarchicalFallbackManager()
        manager.current_level = 1
        manager.circuit_states["primary"] = CircuitBreakerState.OPEN
        manager.failure_counts["primary"] = 5

        manager.reset_circuit("primary")

        assert manager.current_level == 0
        assert manager.circuit_states["primary"] == CircuitBreakerState.CLOSED
        assert manager.failure_counts["primary"] == 0

    def test_get_status(self):
        """
        BEHAVIOR_ID: SELF_023
        BEHAVIOR: Must provide comprehensive status.
        """
        manager = HierarchicalFallbackManager()
        status = manager.get_status()

        assert "current_level" in status
        assert "current_provider" in status
        assert "circuit_states" in status
        assert "failure_counts" in status


# ============================================================================
# D. REMEDIATION POLICY
# ============================================================================

class TestRemediationPolicy:
    """HIGH: Policy must define healing parameters."""

    def test_default_values(self):
        """
        BEHAVIOR_ID: SELF_024
        BEHAVIOR: Must have sensible defaults.
        """
        policy = RemediationPolicy(service_name="test")
        assert policy.failure_threshold == 3
        assert policy.cooldown_seconds == 300
        assert policy.max_retries == 5
        assert policy.critical is False

    def test_custom_values(self):
        """
        BEHAVIOR_ID: SELF_025
        BEHAVIOR: Must accept custom values.
        """
        action = MagicMock()
        policy = RemediationPolicy(
            service_name="critical_db",
            failure_threshold=1,
            cooldown_seconds=60,
            action=action,
            max_retries=10,
            critical=True,
        )
        assert policy.failure_threshold == 1
        assert policy.critical is True
        assert policy.action is action


# ============================================================================
# E. SELF-HEALING MANAGER - INITIALIZATION
# ============================================================================

class TestSelfHealingInitialization:
    """CRITICAL: Must initialize with correct defaults."""

    def test_default_check_interval(self):
        """
        BEHAVIOR_ID: SELF_026
        BEHAVIOR: Default check interval must be 30s.
        """
        manager = SelfHealingManager()
        assert manager.check_interval == 30

    def test_default_failure_threshold(self):
        """
        BEHAVIOR_ID: SELF_027
        BEHAVIOR: Default failure threshold must be 3.
        """
        manager = SelfHealingManager()
        assert manager.failure_threshold == 3

    def test_default_heal_cooldown(self):
        """
        BEHAVIOR_ID: SELF_028
        BEHAVIOR: Default heal cooldown must be 5 minutes.
        """
        manager = SelfHealingManager()
        assert manager.heal_cooldown == timedelta(minutes=5)

    def test_initializes_aioops_components(self):
        """
        BEHAVIOR_ID: SELF_029
        BEHAVIOR: Must initialize AIOps components.
        """
        manager = SelfHealingManager()
        assert manager.confidence_monitor is not None
        assert manager.fallback_manager is not None
        assert manager.drift_monitor is not None
        assert manager.red_team is not None

    def test_default_policies_registered(self):
        """
        BEHAVIOR_ID: SELF_030
        BEHAVIOR: Must register default policies.
        """
        manager = SelfHealingManager()
        assert "database" in manager.policies
        assert "redis" in manager.policies
        assert "memory" in manager.policies

    def test_memory_policy_critical(self):
        """
        BEHAVIOR_ID: SELF_031
        BEHAVIOR: Memory policy must be critical with low threshold.
        """
        manager = SelfHealingManager()
        memory_policy = manager.policies["memory"]
        assert memory_policy.critical is True
        assert memory_policy.failure_threshold == 1


# ============================================================================
# F. SELF-HEALING MANAGER - LIFECYCLE
# ============================================================================

class TestSelfHealingLifecycle:
    """CRITICAL: Must manage lifecycle correctly."""

    @pytest.mark.asyncio
    async def test_starts_monitoring(self):
        """
        BEHAVIOR_ID: SELF_032
        BEHAVIOR: Must start monitoring loop.
        """
        manager = SelfHealingManager()
        await manager.start()

        assert manager._running is True
        assert manager._task is not None

        await manager.stop()

    @pytest.mark.asyncio
    async def test_stops_monitoring(self):
        """
        BEHAVIOR_ID: SELF_033
        BEHAVIOR: Must stop monitoring loop.
        """
        manager = SelfHealingManager()
        await manager.start()
        await manager.stop()

        assert manager._running is False
        assert manager._task is None

    @pytest.mark.asyncio
    async def test_double_start_ignored(self):
        """
        BEHAVIOR_ID: SELF_034
        BEHAVIOR: Double start should be ignored.
        """
        manager = SelfHealingManager()
        await manager.start()
        original_task = manager._task

        await manager.start()  # Double start

        assert manager._task is original_task
        await manager.stop()


# ============================================================================
# G. SELF-HEALING MANAGER - FAILURE HANDLING
# ============================================================================

class TestSelfHealingFailureHandling:
    """CRITICAL: Must handle failures with cooldown and threshold."""

    @pytest.mark.asyncio
    async def test_handles_failure_with_cooldown(self):
        """
        BEHAVIOR_ID: SELF_035
        BEHAVIOR: Must respect heal cooldown.
        """
        manager = SelfHealingManager()
        manager.heal_cooldown = timedelta(seconds=1)
        manager.last_heal["test_service"] = datetime.now()

        # Mock heal action
        heal_called = False
        async def mock_heal():
            nonlocal heal_called
            heal_called = True

        await manager._handle_failure("test_service", mock_heal)

        # Should not heal due to cooldown
        assert heal_called is False

    @pytest.mark.asyncio
    async def test_heals_after_threshold(self):
        """
        BEHAVIOR_ID: SELF_036
        BEHAVIOR: Must heal after failure threshold reached.
        """
        manager = SelfHealingManager()
        manager.failure_threshold = 2
        manager.heal_cooldown = timedelta(seconds=0)  # No cooldown

        heal_called = False
        async def mock_heal():
            nonlocal heal_called
            heal_called = True

        # First failure - below threshold
        await manager._handle_failure("test_service", mock_heal)
        assert heal_called is False

        # Second failure - at threshold
        await manager._handle_failure("test_service", mock_heal)
        assert heal_called is True

    @pytest.mark.asyncio
    async def test_clears_failure_count_on_success(self):
        """
        BEHAVIOR_ID: SELF_037
        BEHAVIOR: Must clear failure count after successful heal.
        """
        manager = SelfHealingManager()
        manager.failure_threshold = 1
        manager.heal_cooldown = timedelta(seconds=0)
        manager.failure_counts["test_service"] = 5

        async def mock_heal():
            pass

        await manager._handle_failure("test_service", mock_heal)

        assert manager.failure_counts.get("test_service", 0) == 0

    @pytest.mark.asyncio
    async def test_persists_incident_on_heal(self):
        """
        BEHAVIOR_ID: SELF_038
        BEHAVIOR: Must persist heal incident.
        """
        manager = SelfHealingManager()
        manager.failure_threshold = 1
        manager.heal_cooldown = timedelta(seconds=0)

        with patch.object(manager, "_persist_incident") as mock_persist:
            async def mock_heal():
                pass

            await manager._handle_failure("test_service", mock_heal)

            mock_persist.assert_called_once()


# ============================================================================
# H. SELF-HEALING MANAGER - HEALTH CHECKS
# ============================================================================

class TestSelfHealingHealthChecks:
    """CRITICAL: Must check service health correctly."""

    @pytest.mark.asyncio
    async def test_checks_database_health(self):
        """
        BEHAVIOR_ID: SELF_039
        BEHAVIOR: Must check database health.
        """
        manager = SelfHealingManager()

        with patch("apps.backend.domain.common.self_healing.get_async_session") as mock_get_session:
            mock_session = AsyncMock()
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=False)
            mock_get_session.return_value = mock_session

            await manager._check_database()

            mock_session.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_checks_redis_health(self):
        """
        BEHAVIOR_ID: SELF_040
        BEHAVIOR: Must check Redis health.
        """
        manager = SelfHealingManager()

        with patch("apps.backend.domain.common.self_healing.get_redis_client") as mock_get_client:
            mock_client = AsyncMock()
            mock_client.ping = AsyncMock()
            mock_get_client.return_value = mock_client

            with patch("apps.backend.core.clients.clear_redis_cache_global", AsyncMock()):
                await manager._check_redis()

                mock_client.ping.assert_called_once()

    @pytest.mark.asyncio
    async def test_checks_memory_health(self):
        """
        BEHAVIOR_ID: SELF_041
        BEHAVIOR: Must check memory pressure.
        """
        manager = SelfHealingManager()
        manager.memory_limit_percent = 50.0  # Low threshold for testing

        with patch("apps.backend.domain.common.self_healing.psutil.virtual_memory") as mock_mem:
            mock_mem.return_value.percent = 90.0  # High memory usage

            with patch.object(manager, "_handle_failure") as mock_handle:
                await manager._check_memory()

                mock_handle.assert_called_once()


# ============================================================================
# I. SELF-HEALING MANAGER - HEALING ACTIONS
# ============================================================================

class TestSelfHealingActions:
    """CRITICAL: Healing actions must work correctly."""

    @pytest.mark.asyncio
    async def test_heals_database(self):
        """
        BEHAVIOR_ID: SELF_042
        BEHAVIOR: Must heal database by refreshing pool.
        """
        manager = SelfHealingManager()

        with patch("apps.backend.core.db.get_async_engine") as mock_get_engine:
            mock_engine = AsyncMock()
            mock_get_engine.return_value = mock_engine

            await manager._heal_database()

            assert mock_engine.dispose.called

    @pytest.mark.asyncio
    async def test_heals_redis(self):
        """
        BEHAVIOR_ID: SELF_043
        BEHAVIOR: Must heal Redis by clearing cache.
        """
        manager = SelfHealingManager()

        with patch("apps.backend.domain.common.self_healing.get_redis_client") as mock_get_client:
            mock_client = MagicMock()
            mock_get_client.return_value = mock_client

            with patch("apps.backend.core.clients.clear_redis_cache_global", AsyncMock()) as mock_clear:
                await manager._heal_redis()

                assert mock_clear.called

    @pytest.mark.asyncio
    async def test_heals_service(self):
        """
        BEHAVIOR_ID: SELF_044
        BEHAVIOR: Must heal specific service.
        """
        manager = SelfHealingManager()

        with patch("apps.backend.domain.common.self_healing.loader") as mock_loader:
            await manager._heal_service("test_service")

            mock_loader.reset.assert_called_once_with("test_service")

    @pytest.mark.asyncio
    async def test_heals_memory(self):
        """
        BEHAVIOR_ID: SELF_045
        BEHAVIOR: Must heal memory aggressively.
        """
        manager = SelfHealingManager()

        with patch.object(manager, "_heal_redis", AsyncMock()) as mock_heal_redis:
            with patch("apps.backend.domain.common.self_healing.loader") as mock_loader:
                with patch("apps.backend.domain.common.self_healing.gc.collect") as mock_gc:
                    await manager._heal_memory()

                    mock_heal_redis.assert_called_once()
                    mock_gc.assert_called_once()


# ============================================================================
# J. SELF-HEALING MANAGER - FALLBACK INTEGRATION
# ============================================================================

class TestSelfHealingFallback:
    """CRITICAL: Must integrate with fallback manager."""

    @pytest.mark.asyncio
    async def test_heals_with_fallback(self):
        """
        BEHAVIOR_ID: SELF_046
        BEHAVIOR: Must attempt healing with fallback.
        """
        manager = SelfHealingManager()

        with patch.object(manager.fallback_manager, "should_fallback", return_value=True):
            with patch.object(manager.fallback_manager, "fallback") as mock_fallback:
                mock_fallback.return_value = {"name": "secondary", "model": "gemini-flash"}

                with patch.object(manager, "_persist_incident", AsyncMock()):
                    result = await manager.heal_with_fallback("test_service", 0.40)

                    assert result is True
                    mock_fallback.assert_called_once()

    @pytest.mark.asyncio
    async def test_fallback_returns_false_when_no_fallback(self):
        """
        BEHAVIOR_ID: SELF_047
        BEHAVIOR: Must return False when no fallback available.
        """
        manager = SelfHealingManager()

        with patch.object(manager.fallback_manager, "should_fallback", return_value=True):
            with patch.object(manager.fallback_manager, "fallback", return_value=None):
                with patch.object(manager, "_persist_incident", AsyncMock()):
                    result = await manager.heal_with_fallback("test_service", 0.40)

                    assert result is False

    def test_records_confidence(self):
        """
        BEHAVIOR_ID: SELF_048
        BEHAVIOR: Must record confidence scores.
        """
        manager = SelfHealingManager()
        manager.record_confidence(0.85)

        assert len(manager.confidence_monitor.scores) == 1
        assert manager.confidence_monitor.scores[0] == 0.85

    def test_gets_aiops_status(self):
        """
        BEHAVIOR_ID: SELF_049
        BEHAVIOR: Must provide AIOps status.
        """
        manager = SelfHealingManager()
        status = manager.get_aiops_status()

        assert "confidence" in status
        assert "fallback" in status
        assert "thresholds" in status

    def test_reset_circuit_breaker(self):
        """
        BEHAVIOR_ID: SELF_050
        BEHAVIOR: Must reset circuit breaker.
        """
        manager = SelfHealingManager()

        with patch.object(manager.fallback_manager, "reset_circuit") as mock_reset:
            manager.reset_circuit_breaker("primary")
            mock_reset.assert_called_once_with("primary")
        assert True  # Verify mock assertion passed


# ============================================================================
# K. ROOT CAUSE ANALYSIS
# ============================================================================

class TestRootCauseAnalysis:
    """HIGH: Must analyze root causes."""

    @pytest.mark.asyncio
    async def test_detects_cascading_failures(self):
        """
        BEHAVIOR_ID: SELF_051
        BEHAVIOR: Must detect multiple service failures.
        """
        manager = SelfHealingManager()
        manager.failure_counts["service1"] = 1
        manager.failure_counts["service2"] = 1

        with patch("apps.backend.domain.common.self_healing.logger") as mock_logger:
            await manager._analyze_root_causes()

            mock_logger.warning.assert_called_once()


# ============================================================================
# L. GLOBAL INSTANCE
# ============================================================================

class TestGlobalInstance:
    """HIGH: Global instance must be available."""

    def test_global_manager_exists(self):
        """
        BEHAVIOR_ID: SELF_052
        BEHAVIOR: Global self_healing_manager must exist.
        """
        from apps.backend.infrastructure.common.self_healing import self_healing_manager
        assert self_healing_manager is not None
        assert isinstance(self_healing_manager, SelfHealingManager)

    def test_get_self_healing_singleton(self):
        """
        BEHAVIOR_ID: SELF_053
        BEHAVIOR: Must return singleton instance.
        """
        manager1 = get_self_healing()
        manager2 = get_self_healing()
        assert manager1 is manager2


# ============================================================================
# M. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    def test_confidence_monitor_returns_float(self):
        """
        BEHAVIOR_ID: SELF_054
        BEHAVIOR: get_average must return float.
        """
        monitor = ConfidenceMonitor()
        result = monitor.get_average()
        assert isinstance(result, float)

    def test_fallback_manager_returns_bool(self):
        """
        BEHAVIOR_ID: SELF_055
        BEHAVIOR: should_fallback must return bool.
        """
        manager = HierarchicalFallbackManager()
        result = manager.should_fallback(0.5)
        assert isinstance(result, bool)

    def test_heal_with_fallback_returns_bool(self):
        """
        BEHAVIOR_ID: SELF_056
        BEHAVIOR: heal_with_fallback must return bool.
        """
        manager = SelfHealingManager()
        # Test with mocked dependencies
        with patch.object(manager.fallback_manager, "should_fallback", return_value=False):
            result = asyncio.run(manager.heal_with_fallback("test", 0.9))
            assert isinstance(result, bool)

    def test_get_status_returns_dict(self):
        """
        BEHAVIOR_ID: SELF_057
        BEHAVIOR: get_status must return dict.
        """
        manager = SelfHealingManager()
        result = manager.get_status()
        assert isinstance(result, dict)

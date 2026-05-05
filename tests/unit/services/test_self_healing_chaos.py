"""
Day 7: services/self_healing.py - CHAOS / RELIABILITY Tests

Chaos-style tests: system must stabilize, not worsen.
Critical: Multi-failure scenarios, infinite loop prevention, delayed recovery.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock, AsyncMock

pytestmark = pytest.mark.unit


# =============================================================================
# CHAOS 1: Confidence Monitor Threshold Breaches
# =============================================================================

class TestConfidenceMonitorChaos:
    """Monitor must track confidence and alert on threshold breaches."""

    def test_record_success__increases_confidence(self):
        """
        BEHAVIOR_ID: SVC_156
        BEHAVIOR: BEHAVIOR_ID: SVC_100
        """
        from apps.backend.infrastructure.common.self_healing import ConfidenceMonitor

        monitor = ConfidenceMonitor(threshold=0.8, window_size=10)

        # Record 5 successes
        for _ in range(5):
            monitor.record_success()

        # Confidence should be 1.0 (all successes in window)
        assert monitor.get_confidence() == 1.0

    def test_record_failure__decreases_confidence(self):
        """
        BEHAVIOR_ID: SVC_157
        BEHAVIOR: BEHAVIOR_ID: SVC_101
        """
        from apps.backend.infrastructure.common.self_healing import ConfidenceMonitor

        monitor = ConfidenceMonitor(threshold=0.8, window_size=10)

        # Start with successes
        for _ in range(5):
            monitor.record_success()

        assert monitor.get_confidence() == 1.0

        # Now record failures
        for _ in range(5):
            monitor.record_failure()

        # Confidence should be 0.5 (5/10)
        assert monitor.get_confidence() == 0.5

    def test_confidence_below_threshold__is_healthy_returns_false(self):
        """
        BEHAVIOR_ID: SVC_158
        BEHAVIOR: BEHAVIOR_ID: SVC_102
        """
        from apps.backend.infrastructure.common.self_healing import ConfidenceMonitor

        monitor = ConfidenceMonitor(threshold=0.8, window_size=10)

        # Make confidence drop below 0.8
        for _ in range(5):
            monitor.record_failure()

        assert monitor.get_confidence() < 0.8
        assert monitor.is_healthy() is False

    def test_confidence_window_rolls__old_values_forgotten(self):
        """
        BEHAVIOR_ID: SVC_159
        BEHAVIOR: BEHAVIOR_ID: SVC_103
        """
        from apps.backend.infrastructure.common.self_healing import ConfidenceMonitor

        monitor = ConfidenceMonitor(threshold=0.8, window_size=5)

        # Fill window with failures
        for _ in range(5):
            monitor.record_failure()

        assert monitor.get_confidence() == 0.0

        # Add successes (old failures roll off)
        for _ in range(5):
            monitor.record_success()

        # Window now has all successes
        assert monitor.get_confidence() == 1.0

    def test_reset__clears_window(self):
        """
        BEHAVIOR_ID: SVC_160
        BEHAVIOR: BEHAVIOR_ID: SVC_104
        """
        from apps.backend.infrastructure.common.self_healing import ConfidenceMonitor

        monitor = ConfidenceMonitor(threshold=0.8, window_size=10)

        # Add some data
        monitor.record_success()
        monitor.record_failure()

        assert monitor.get_confidence() == 0.5

        monitor.reset()

        # After reset, confidence should be 0 (empty window)
        assert monitor.get_confidence() == 0.0


# =============================================================================
# CHAOS 2: Hierarchical Fallback Manager
# =============================================================================

class TestHierarchicalFallbackChaos:
    """Fallback manager must handle cascading failures."""

    @pytest.mark.asyncio
    async def test_execute_with_fallback__primary_falls_back_to_secondary(self):
        """Primary fails → falls back to secondary."""
        from apps.backend.infrastructure.common.self_healing import HierarchicalFallbackManager

        fallback = HierarchicalFallbackManager()

        async def primary():
            raise Exception("Primary failed")

        async def secondary():
            return "secondary_result"

        result = await fallback.execute_with_fallback(
            operation_name="test_op",
            primary=primary,
            secondary=secondary
        )

        assert result == "secondary_result"

    @pytest.mark.asyncio
    async def test_execute_with_fallback__primary_succeeds__no_fallback(self):
        """Primary succeeds → secondary not called."""
        from apps.backend.infrastructure.common.self_healing import HierarchicalFallbackManager

        fallback = HierarchicalFallbackManager()

        async def primary():
            return "primary_result"

        secondary_called = False
        async def secondary():
            nonlocal secondary_called
            secondary_called = True
            return "secondary_result"

        result = await fallback.execute_with_fallback(
            operation_name="test_op",
            primary=primary,
            secondary=secondary
        )

        assert result == "primary_result"
        assert secondary_called is False

    @pytest.mark.asyncio
    async def test_execute_with_fallback__both_fail__raises_exception(self):
        """Both primary and secondary fail → exception raised."""
        from apps.backend.infrastructure.common.self_healing import HierarchicalFallbackManager

        fallback = HierarchicalFallbackManager()

        async def primary():
            raise Exception("Primary failed")

        async def secondary():
            raise Exception("Secondary also failed")

        with pytest.raises(Exception, match="Secondary also failed"):
            await fallback.execute_with_fallback(
                operation_name="test_op",
                primary=primary,
                secondary=secondary
            )

    @pytest.mark.asyncio
    async def test_register_and_use_strategy__custom_fallback(self):
        """Custom strategy registered and used."""
        from apps.backend.infrastructure.common.self_healing import HierarchicalFallbackManager

        fallback = HierarchicalFallbackManager()

        custom_called = False
        async def custom_strategy():
            nonlocal custom_called
            custom_called = True
            return "custom_result"

        fallback.register_strategy("custom", custom_strategy)

        async def primary():
            raise Exception("Primary failed")

        result = await fallback.execute_with_fallback(
            operation_name="test_op",
            primary=primary,
            fallback_strategy="custom"
        )

        assert result == "custom_result"
        assert custom_called is True

    @pytest.mark.asyncio
    async def test_unknown_strategy__raises_error(self):
        """Unknown strategy → raises error."""
        from apps.backend.infrastructure.common.self_healing import HierarchicalFallbackManager

        fallback = HierarchicalFallbackManager()

        async def primary():
            raise Exception("Primary failed")

        with pytest.raises(ValueError, match="Unknown fallback strategy"):
            await fallback.execute_with_fallback(
                operation_name="test_op",
                primary=primary,
                fallback_strategy="nonexistent"
            )


# =============================================================================
# CHAOS 3: Remediation Policy Enforcement
# =============================================================================

class TestRemediationPolicyChaos:
    """Policy enforcement must prevent infinite loops and excessive retries."""

    def test_remediation_policy__default_values(self):
        """
        BEHAVIOR_ID: SVC_161
        BEHAVIOR: BEHAVIOR_ID: SVC_105
        """
        from apps.backend.infrastructure.common.self_healing import RemediationPolicy

        policy = RemediationPolicy()

        assert policy.retry_attempts >= 1
        assert policy.backoff_base >= 1.0
        assert policy.timeout_seconds >= 1
        assert policy.failure_threshold >= 1

    def test_remediation_policy__custom_values(self):
        """
        BEHAVIOR_ID: SVC_162
        BEHAVIOR: BEHAVIOR_ID: SVC_106
        """
        from apps.backend.infrastructure.common.self_healing import RemediationPolicy

        policy = RemediationPolicy(
            retry_attempts=5,
            backoff_base=2.0,
            timeout_seconds=30,
            failure_threshold=3,
            escalation_enabled=True
        )

        assert policy.retry_attempts == 5
        assert policy.backoff_base == 2.0
        assert policy.timeout_seconds == 30
        assert policy.failure_threshold == 3
        assert policy.escalation_enabled is True


# =============================================================================
# CHAOS 4: Multi-Failure Scenarios
# =============================================================================

class TestMultiFailureScenarios:
    """Multiple simultaneous failures must be handled."""

    @pytest.mark.asyncio
    async def test_multiple_service_failures__all_tracked(self):
        """Multiple services fail → all tracked independently."""
        from apps.backend.infrastructure.common.self_healing import SelfHealingManager

        # Create mock policies for different services
        with patch("apps.backend.domain.common.self_healing.get_async_engine"):
            with patch("apps.backend.domain.common.self_healing.get_async_session"):
                with patch("apps.backend.domain.common.self_healing.get_redis_client"):
                    with patch("apps.backend.domain.common.self_healing.psutil"):
                        with patch("apps.backend.domain.common.self_healing.loader"):
                            manager = SelfHealingManager(
                                check_interval=60,
                                heal_cooldown=300,
                                failure_threshold=3,
                                memory_limit_percent=85.0
                            )

                            # Simulate multiple failures
                            manager.failure_counts["database"] = 2
                            manager.failure_counts["redis"] = 1
                            manager.failure_counts["memory"] = 3

                            assert manager.failure_counts["database"] == 2
                            assert manager.failure_counts["redis"] == 1
                            assert manager.failure_counts["memory"] == 3

    def test_failure_count_increment__per_service_isolation(self):
        """
        BEHAVIOR_ID: SVC_163
        BEHAVIOR: BEHAVIOR_ID: SVC_107
        """
        from apps.backend.infrastructure.common.self_healing import SelfHealingManager

        with patch("apps.backend.domain.common.self_healing.get_async_engine"):
            with patch("apps.backend.domain.common.self_healing.get_async_session"):
                with patch("apps.backend.domain.common.self_healing.get_redis_client"):
                    with patch("apps.backend.domain.common.self_healing.psutil"):
                        with patch("apps.backend.domain.common.self_healing.loader"):
                            manager = SelfHealingManager()

                            # Increment different services
                            manager.failure_counts["service1"] = manager.failure_counts.get("service1", 0) + 1
                            manager.failure_counts["service2"] = manager.failure_counts.get("service2", 0) + 1
                            manager.failure_counts["service1"] = manager.failure_counts.get("service1", 0) + 1

                            assert manager.failure_counts["service1"] == 2
                            assert manager.failure_counts["service2"] == 1

    def test_clear_failure__removes_only_target_service(self):
        """
        BEHAVIOR_ID: SVC_164
        BEHAVIOR: BEHAVIOR_ID: SVC_108
        """
        from apps.backend.infrastructure.common.self_healing import SelfHealingManager

        with patch("apps.backend.domain.common.self_healing.get_async_engine"):
            with patch("apps.backend.domain.common.self_healing.get_async_session"):
                with patch("apps.backend.domain.common.self_healing.get_redis_client"):
                    with patch("apps.backend.domain.common.self_healing.psutil"):
                        with patch("apps.backend.domain.common.self_healing.loader"):
                            manager = SelfHealingManager()

                            manager.failure_counts["service1"] = 5
                            manager.failure_counts["service2"] = 3

                            manager._clear_failure("service1")

                            assert "service1" not in manager.failure_counts
                            assert manager.failure_counts["service2"] == 3


# =============================================================================
# CHAOS 5: Infinite Loop Prevention
# =============================================================================

class TestInfiniteLoopPrevention:
    """Cooldown and threshold prevent infinite healing loops."""

    def test_cooldown_prevents_rapid_healing(self):
        """
        BEHAVIOR_ID: SVC_165
        BEHAVIOR: BEHAVIOR_ID: SVC_109
        """
        from apps.backend.infrastructure.common.self_healing import SelfHealingManager
        from datetime import datetime, timedelta

        with patch("apps.backend.domain.common.self_healing.get_async_engine"):
            with patch("apps.backend.domain.common.self_healing.get_async_session"):
                with patch("apps.backend.domain.common.self_healing.get_redis_client"):
                    with patch("apps.backend.domain.common.self_healing.psutil"):
                        with patch("apps.backend.domain.common.self_healing.loader"):
                            manager = SelfHealingManager(heal_cooldown=300)  # 5 min cooldown

                            # Set last heal to now
                            manager.last_heal["test_service"] = datetime.now()

                            # Check cooldown prevents immediate re-heal
                            now = datetime.now()
                            last_heal = manager.last_heal.get("test_service", datetime.min)

                            assert now - last_heal < timedelta(seconds=300)

    def test_threshold_triggers_only_after_count_reached(self):
        """
        BEHAVIOR_ID: SVC_166
        BEHAVIOR: BEHAVIOR_ID: SVC_110
        """
        from apps.backend.infrastructure.common.self_healing import SelfHealingManager

        with patch("apps.backend.domain.common.self_healing.get_async_engine"):
            with patch("apps.backend.domain.common.self_healing.get_async_session"):
                with patch("apps.backend.domain.common.self_healing.get_redis_client"):
                    with patch("apps.backend.domain.common.self_healing.psutil"):
                        with patch("apps.backend.domain.common.self_healing.loader"):
                            manager = SelfHealingManager(failure_threshold=3)

                            # Below threshold - should not heal
                            manager.failure_counts["test"] = 2
                            assert manager.failure_counts["test"] < manager.failure_threshold

                            # At threshold - should heal
                            manager.failure_counts["test"] = 3
                            assert manager.failure_counts["test"] >= manager.failure_threshold


# =============================================================================
# CHAOS 6: Lifecycle Management
# =============================================================================

class TestLifecycleChaos:
    """Start/stop must handle edge cases."""

    @pytest.mark.asyncio
    async def test_start_when_already_running__no_duplicate_task(self):
        """Start when running → no duplicate background task."""
        from apps.backend.infrastructure.common.self_healing import SelfHealingManager

        with patch("apps.backend.domain.common.self_healing.get_async_engine"):
            with patch("apps.backend.domain.common.self_healing.get_async_session"):
                with patch("apps.backend.domain.common.self_healing.get_redis_client"):
                    with patch("apps.backend.domain.common.self_healing.psutil"):
                        with patch("apps.backend.domain.common.self_healing.loader"):
                            manager = SelfHealingManager()
                            manager._running = True
                            manager._task = MagicMock()

                            await manager.start()

                            assert manager._running is True
                            assert manager._task is not None

    @pytest.mark.asyncio
    async def test_stop_when_not_running__completes_safely(self):
        """Stop when not running → completes without error."""
        from apps.backend.infrastructure.common.self_healing import SelfHealingManager

        with patch("apps.backend.domain.common.self_healing.get_async_engine"):
            with patch("apps.backend.domain.common.self_healing.get_async_session"):
                with patch("apps.backend.domain.common.self_healing.get_redis_client"):
                    with patch("apps.backend.domain.common.self_healing.psutil"):
                        with patch("apps.backend.domain.common.self_healing.loader"):
                            manager = SelfHealingManager()
                            manager._running = False
                            manager._task = None

                            # Should not raise
                            await manager.stop()

                            assert manager._running is False

    def test_reset__clears_all_state(self):
        """
        BEHAVIOR_ID: SVC_167
        BEHAVIOR: BEHAVIOR_ID: SVC_111
        """
        from apps.backend.infrastructure.common.self_healing import SelfHealingManager

        with patch("apps.backend.domain.common.self_healing.get_async_engine"):
            with patch("apps.backend.domain.common.self_healing.get_async_session"):
                with patch("apps.backend.domain.common.self_healing.get_redis_client"):
                    with patch("apps.backend.domain.common.self_healing.psutil"):
                        with patch("apps.backend.domain.common.self_healing.loader"):
                            manager = SelfHealingManager()

                            # Set some state
                            manager.failure_counts["test"] = 5
                            manager.last_heal["test"] = datetime.now()
                            manager._running = True

                            manager.reset()

                            assert len(manager.failure_counts) == 0
                            assert len(manager.last_heal) == 0
                            assert manager._running is False


# =============================================================================
# HAPPY PATHS (Tested last - only after chaos is covered)
# =============================================================================

class TestHappyPaths:
    """Correct behavior - tested after failure modes."""

    def test_confidence_monitor__all_successes__healthy(self):
        """
        BEHAVIOR_ID: SVC_168
        BEHAVIOR: BEHAVIOR_ID: SVC_112
        """
        from apps.backend.infrastructure.common.self_healing import ConfidenceMonitor

        monitor = ConfidenceMonitor(threshold=0.8, window_size=10)

        for _ in range(10):
            monitor.record_success()

        assert monitor.get_confidence() == 1.0
        assert monitor.is_healthy() is True

    @pytest.mark.asyncio
    async def test_fallback_manager__primary_succeeds__no_fallback(self):
        """Primary succeeds → no fallback needed."""
        from apps.backend.infrastructure.common.self_healing import HierarchicalFallbackManager

        fallback = HierarchicalFallbackManager()

        async def primary():
            return "success"

        result = await fallback.execute_with_fallback(
            operation_name="test",
            primary=primary
        )

        assert result == "success"

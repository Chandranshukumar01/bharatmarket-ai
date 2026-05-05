"""
Phase 5: quality_control/control_plane.py - POLICY ENFORCEMENT Tests

Critical: This controls all quality gates. Failure = blind production.
Tests: Policy failures, action execution, state transitions, alert routing.
"""

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

pytestmark = pytest.mark.unit


# =============================================================================
# FAILURE MODE 1: Policy Execution Failures
# =============================================================================


class TestPolicyExecutionFailures:
    """Policy failures must be caught and escalated."""

    @pytest.mark.asyncio
    async def test_evaluate_quality__policy_raises_exception__violation_created(self):
        """Policy raises exception → violation created for policy failure."""
        from apps.backend.quality_control.control_plane import QualityControlPlane

        # Reset singleton for test
        QualityControlPlane.reset_singleton()
        plane = QualityControlPlane()

        # Register failing policy
        def failing_policy():
            raise ValueError("Database connection failed")

        plane.register_policy("db_check", failing_policy)

        violations = await plane.evaluate_quality()

        assert len(violations) == 1
        assert violations[0].violation_type == "policy_failure"
        assert violations[0].severity == "high"

    @pytest.mark.asyncio
    async def test_evaluate_quality__multiple_policies_one_fails__others_run(self):
        """One policy fails → others still evaluated."""
        from apps.backend.quality_control.control_plane import QualityControlPlane

        QualityControlPlane.reset_singleton()
        plane = QualityControlPlane()

        call_count = 0

        def good_policy():
            nonlocal call_count
            call_count += 1
            return None

        def bad_policy():
            raise ValueError("Error")

        plane.register_policy("good", good_policy)
        plane.register_policy("bad", bad_policy)

        violations = await plane.evaluate_quality()

        assert call_count == 1  # Good policy was called
        assert len(violations) == 1  # Bad policy created violation

    @pytest.mark.asyncio
    async def test_evaluate_quality__no_policies__empty_violations(self):
        """No policies registered → no violations."""
        from apps.backend.quality_control.control_plane import QualityControlPlane

        QualityControlPlane.reset_singleton()
        plane = QualityControlPlane()

        violations = await plane.evaluate_quality()

        assert violations == []


# =============================================================================
# FAILURE MODE 2: Action Execution Failures
# =============================================================================


class TestActionExecutionFailures:
    """Action failures must not crash control plane."""

    @pytest.mark.asyncio
    async def test_execute_decision__handler_raises__graceful_failure(self):
        """Action handler raises → logged, not crashed."""
        from apps.backend.quality_control.control_plane import (
            ActionType,
            QualityControlPlane,
            QualityViolation,
        )

        QualityControlPlane.reset_singleton()
        plane = QualityControlPlane()

        # Mock alert router to raise
        plane.alert_router.send_alert = AsyncMock(side_effect=Exception("Slack down"))

        violation = QualityViolation(
            component="test",
            violation_type="test_violation",
            severity="high",
            description="Test",
            timestamp=datetime.now(),
            suggested_action=ActionType.ALERT,
        )

        decision = await plane.make_decision(violation)
        success = await plane.execute_decision(decision)

        assert success is False  # Failed but didn't crash

    @pytest.mark.asyncio
    async def test_execute_decision__unknown_action__returns_true(self):
        """Unknown action type → no-op returns True."""
        from apps.backend.quality_control.control_plane import (
            ActionType,
            ControlDecision,
            QualityControlPlane,
        )

        QualityControlPlane.reset_singleton()
        plane = QualityControlPlane()

        # Create decision with invalid action
        decision = ControlDecision(
            violation=MagicMock(),
            action=ActionType.NONE,
            reason="Test",
            executed_at=datetime.now(),
            success=False,
        )

        success = await plane.execute_decision(decision)

        assert success is True  # No-op succeeds


# =============================================================================
# FAILURE MODE 3: State Machine Edge Cases
# =============================================================================


class TestStateMachineEdgeCases:
    """State machine must handle all violation combinations."""

    def test_determine_action__unknown_violation_type__defaults_to_warn(self):
        """
        BEHAVIOR_ID: QC_098
        BEHAVIOR: BEHAVIOR_ID: QC_058
        """
        from apps.backend.quality_control.control_plane import (
            ActionType,
            QualityStateMachine,
            QualityViolation,
        )

        sm = QualityStateMachine()

        violation = QualityViolation(
            component="test",
            violation_type="completely_unknown_type",
            severity="medium",
            description="Unknown",
            timestamp=datetime.now(),
        )

        action = sm.determine_action(violation)

        assert action == ActionType.WARN

    def test_determine_action__critical_prediction_drift__rollback(self):
        """
        BEHAVIOR_ID: QC_099
        BEHAVIOR: BEHAVIOR_ID: QC_059
        """
        from apps.backend.quality_control.control_plane import (
            ActionType,
            QualityStateMachine,
            QualityViolation,
        )

        sm = QualityStateMachine()

        violation = QualityViolation(
            component="ml",
            violation_type="prediction_drift",
            severity="critical",
            description="Drift detected",
            timestamp=datetime.now(),
        )

        action = sm.determine_action(violation)

        assert action == ActionType.ROLLBACK

    def test_should_require_human__critical_severity__always_true(self):
        """
        BEHAVIOR_ID: QC_100
        BEHAVIOR: BEHAVIOR_ID: QC_060
        """
        from apps.backend.quality_control.control_plane import (
            ActionType,
            QualityStateMachine,
            QualityViolation,
        )

        sm = QualityStateMachine()

        violation = QualityViolation(
            component="test",
            violation_type="test",
            severity="critical",
            description="Critical",
            timestamp=datetime.now(),
            suggested_action=ActionType.WARN,  # Even for warn action
        )

        assert sm.should_require_human(violation, ActionType.WARN) is True

    def test_should_require_human__rollback_action__requires_human(self):
        """
        BEHAVIOR_ID: QC_101
        BEHAVIOR: BEHAVIOR_ID: QC_061
        """
        from apps.backend.quality_control.control_plane import (
            ActionType,
            QualityStateMachine,
            QualityViolation,
        )

        sm = QualityStateMachine()

        violation = QualityViolation(
            component="test",
            violation_type="test",
            severity="medium",  # Not critical
            description="Medium",
            timestamp=datetime.now(),
        )

        assert sm.should_require_human(violation, ActionType.ROLLBACK) is True


# =============================================================================
# FAILURE MODE 4: Alert Routing Failures
# =============================================================================


class TestAlertRoutingFailures:
    """Alert routing must handle channel failures gracefully."""

    @pytest.mark.asyncio
    async def test_send_alert__channel_raises__other_channels_still_run(self):
        """One channel fails → others still notified."""
        from apps.backend.quality_control.control_plane import AlertRouter

        router = AlertRouter()

        good_channel = MagicMock()
        bad_channel = MagicMock(side_effect=Exception("Network error"))

        router.register_channel(good_channel)
        router.register_channel(bad_channel)

        await router.send_alert("Test", "high")

        good_channel.assert_called_once()  # Good channel was called
        bad_channel.assert_called_once()  # Bad channel was called (and failed)

    @pytest.mark.asyncio
    async def test_send_alert__no_channels__logs_only(self):
        """No channels registered → logs, no crash."""
        from apps.backend.quality_control.control_plane import AlertRouter

        router = AlertRouter()

        # Should not raise
        await router.send_alert("Test", "info")

        assert len(router.alert_history) == 1


# =============================================================================
# FAILURE MODE 5: Singleton Pattern Issues
# =============================================================================


class TestSingletonIssues:
    """Singleton must reset cleanly for tests."""

    def test_singleton__multiple_instances__same_object(self):
        """
        BEHAVIOR_ID: QC_102
        BEHAVIOR: BEHAVIOR_ID: QC_062
        """
        from apps.backend.quality_control.control_plane import QualityControlPlane

        QualityControlPlane.reset_singleton()
        plane1 = QualityControlPlane()
        plane2 = QualityControlPlane()

        assert plane1 is plane2

    def test_reset_singleton__creates_new_instance(self):
        """
        BEHAVIOR_ID: QC_103
        BEHAVIOR: BEHAVIOR_ID: QC_063
        """
        from apps.backend.quality_control.control_plane import QualityControlPlane

        QualityControlPlane.reset_singleton()
        plane1 = QualityControlPlane()

        QualityControlPlane.reset_singleton()
        plane2 = QualityControlPlane()

        assert plane1 is not plane2

    def test_reset_singleton__clears_state(self):
        """
        BEHAVIOR_ID: QC_104
        BEHAVIOR: BEHAVIOR_ID: QC_064
        """
        from apps.backend.quality_control.control_plane import QualityControlPlane

        QualityControlPlane.reset_singleton()
        plane = QualityControlPlane()

        # Add some state
        plane.policies["test"] = lambda: None
        plane.violations.append(MagicMock())

        QualityControlPlane.reset_singleton()
        plane2 = QualityControlPlane()

        assert len(plane2.policies) == 0
        assert len(plane2.violations) == 0


# =============================================================================
# FAILURE MODE 6: System Mode Transitions
# =============================================================================


class TestSystemModeTransitions:
    """System mode must transition correctly based on violations."""

    @pytest.mark.asyncio
    async def test_update_system_mode__3_critical__emergency(self):
        """3 critical violations → EMERGENCY mode."""
        from apps.backend.quality_control.control_plane import (
            QualityControlPlane,
            SystemMode,
        )

        QualityControlPlane.reset_singleton()
        plane = QualityControlPlane()

        # Create 3 critical decisions
        for _ in range(3):
            plane.decisions.append(MagicMock())
            plane.decisions[-1].violation.severity = "critical"

        await plane._update_system_mode()

        assert plane.current_mode == SystemMode.EMERGENCY

    @pytest.mark.asyncio
    async def test_update_system_mode__no_violations__normal(self):
        """No violations → NORMAL mode."""
        from apps.backend.quality_control.control_plane import QualityControlPlane, SystemMode

        QualityControlPlane.reset_singleton()
        plane = QualityControlPlane()
        plane.current_mode = SystemMode.DEGRADED  # Start degraded

        # No decisions
        await plane._update_system_mode()

        assert plane.current_mode == SystemMode.NORMAL


# =============================================================================
# HAPPY PATHS (Tested last)
# =============================================================================


class TestHappyPaths:
    """Correct behavior - tested after failure modes."""

    @pytest.mark.asyncio
    async def test_evaluate_quality__policy_passes__no_violation(self):
        """Policy passes → no violation created."""
        from apps.backend.quality_control.control_plane import QualityControlPlane

        QualityControlPlane.reset_singleton()
        plane = QualityControlPlane()

        plane.register_policy("test", lambda: None)

        violations = await plane.evaluate_quality()

        assert violations == []

    @pytest.mark.asyncio
    async def test_execute_decision__alert_action__sends_alert(self):
        """ALERT action → alert sent successfully."""
        from apps.backend.quality_control.control_plane import (
            ActionType,
            QualityControlPlane,
            QualityViolation,
        )

        QualityControlPlane.reset_singleton()
        plane = QualityControlPlane()

        plane.alert_router.send_alert = AsyncMock(return_value=None)

        violation = QualityViolation(
            component="test",
            violation_type="test",
            severity="high",
            description="Test alert",
            timestamp=datetime.now(),
            suggested_action=ActionType.ALERT,
        )

        decision = await plane.make_decision(violation)
        success = await plane.execute_decision(decision)

        assert success is True
        plane.alert_router.send_alert.assert_called_once()

    def test_get_system_status__returns_all_fields(self):
        """
        BEHAVIOR_ID: QC_105
        BEHAVIOR: BEHAVIOR_ID: QC_065
        """
        from apps.backend.quality_control.control_plane import QualityControlPlane

        QualityControlPlane.reset_singleton()
        plane = QualityControlPlane()

        status = plane.get_system_status()

        assert "mode" in status
        assert "running" in status
        assert "policies_registered" in status
        assert "total_violations" in status

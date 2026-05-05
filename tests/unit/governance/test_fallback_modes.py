"""Tests for governance fallback and degradation.

BEHAVIOR: Service degradation, fallback mode, safe defaults
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
"""

from unittest.mock import patch

import pytest


class TestServiceDegradation:
    """Service degradation triggers fallback behavior."""

    def test_missing_policies_trigger_runtime_error(self):
        """
        BEHAVIOR_ID: GOV_110
        BEHAVIOR: BEHAVIOR_ID: GOV_066
        """
        from apps.backend.utils.governance import GovernanceEngine

        engine = GovernanceEngine()

        with patch.object(engine, "policies", None):
            with pytest.raises(RuntimeError):
                engine.make_decision({"user": "test", "action": "read"})
        assert True  # Verify exception was raised


class TestFallbackMode:
    """Fallback mode provides safe defaults."""

    def test_fallback_mode_returns_deny(self):
        """
        BEHAVIOR_ID: GOV_111
        BEHAVIOR: BEHAVIOR_ID: GOV_067
        """
        from apps.backend.utils.governance import GovernanceEngine

        engine = GovernanceEngine()
        engine.enable_fallback_mode()

        decision = engine.make_decision({"user": "test", "action": "read"})

        assert decision["allowed"] is False
        assert decision["fallback_mode"] is True

    def test_fallback_mode_flag_is_set(self):
        """
        BEHAVIOR_ID: GOV_112
        BEHAVIOR: BEHAVIOR_ID: GOV_068
        """
        from apps.backend.utils.governance import GovernanceEngine

        engine = GovernanceEngine()
        engine.enable_fallback_mode()

        assert engine.fallback_mode is True


class TestSafeDefaults:
    """Safe defaults are applied in uncertain situations."""

    def test_no_matching_policy_returns_deny(self):
        """
        BEHAVIOR_ID: GOV_113
        BEHAVIOR: BEHAVIOR_ID: GOV_069
        """
        from apps.backend.utils.governance import GovernanceEngine

        engine = GovernanceEngine()
        # No policies registered

        decision = engine.make_decision({"user": "test", "action": "delete"})

        assert decision["allowed"] is False

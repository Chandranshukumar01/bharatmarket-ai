"""Tests for governance engine lifecycle.

BEHAVIOR: Engine initialization, policy registration/unregistration
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
"""

import pytest


class TestEngineInitialization:
    """Engine initializes with required components."""

    def test_engine_has_policy_cache(self):
        """
        BEHAVIOR_ID: GOV_101
        BEHAVIOR: BEHAVIOR_ID: GOV_057
        """
        from apps.backend.utils.governance import GovernanceEngine

        engine = GovernanceEngine()

        assert engine.policies is not None
        assert engine.policy_cache is not None
        assert engine.audit_log is not None

    def test_engine_starts_in_stopped_state(self):
        """
        BEHAVIOR_ID: GOV_102
        BEHAVIOR: BEHAVIOR_ID: GOV_058
        """
        from apps.backend.utils.governance import GovernanceEngine

        engine = GovernanceEngine()

        assert engine.is_running is False


class TestPolicyRegistration:
    """Policies can be registered and unregistered."""

    def test_policy_registration_adds_to_policies(self):
        """
        BEHAVIOR_ID: GOV_103
        BEHAVIOR: BEHAVIOR_ID: GOV_059
        """
        from apps.backend.utils.governance import GovernanceEngine, GovernancePolicy

        engine = GovernanceEngine()
        policy = GovernancePolicy(name="data_protection", version="1.0", rules={})

        engine.register_policy(policy)

        assert "data_protection" in engine.policies
        assert engine.policies["data_protection"].version == "1.0"

    def test_policy_unregistration_removes_from_policies(self):
        """
        BEHAVIOR_ID: GOV_104
        BEHAVIOR: BEHAVIOR_ID: GOV_060
        """
        from apps.backend.utils.governance import GovernanceEngine, GovernancePolicy

        engine = GovernanceEngine()
        policy = GovernancePolicy(name="test_policy")
        engine.register_policy(policy)

        engine.unregister_policy("test_policy")

        assert "test_policy" not in engine.policies

    def test_unregister_nonexistent_policy_is_safe(self):
        """
        BEHAVIOR_ID: GOV_105
        BEHAVIOR: BEHAVIOR_ID: GOV_061
        """
        from apps.backend.utils.governance import GovernanceEngine

        engine = GovernanceEngine()

        # Should not raise
        engine.unregister_policy("nonexistent_policy")

        assert "nonexistent_policy" not in engine.policies

"""Tests for governance error handling.

BEHAVIOR: Invalid policy handling, malformed context, conflict resolution
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
"""

import pytest


class TestInvalidPolicyHandling:
    """Invalid policies are rejected with clear errors."""

    def test_none_rules_raise_value_error(self):
        """
        BEHAVIOR_ID: GOV_106
        BEHAVIOR: BEHAVIOR_ID: GOV_062
        """
        from apps.backend.utils.governance import GovernanceEngine, GovernancePolicy

        engine = GovernanceEngine()

        with pytest.raises(ValueError):
            invalid_policy = GovernancePolicy(name="invalid", rules=None)
            engine.register_policy(invalid_policy)
        assert True  # Verify exception was raised


class TestMalformedContextHandling:
    """Malformed contexts are handled gracefully."""

    def test_none_context_raises_error(self):
        """
        BEHAVIOR_ID: GOV_107
        BEHAVIOR: BEHAVIOR_ID: GOV_063
        """
        from apps.backend.utils.governance import GovernanceEngine, GovernancePolicy

        engine = GovernanceEngine()
        policy = GovernancePolicy(
            name="test", rules={"r1": {"condition": "True", "action": "allow"}}
        )
        engine.register_policy(policy)

        with pytest.raises(ValueError):
            engine.make_decision(None)
        assert True  # Verify exception was raised

    def test_empty_context_is_handled(self):
        """
        BEHAVIOR_ID: GOV_108
        BEHAVIOR: BEHAVIOR_ID: GOV_064
        """
        from apps.backend.utils.governance import GovernanceEngine, GovernancePolicy

        engine = GovernanceEngine()
        policy = GovernancePolicy(
            name="test", rules={"r1": {"condition": "True", "action": "allow"}}
        )
        engine.register_policy(policy)

        with pytest.raises(ValueError):
            engine.make_decision({})
        assert True  # Verify exception was raised


class TestPolicyConflictResolution:
    """Conflicting policies are resolved safely."""

    def test_deny_wins_over_allow_conflict(self):
        """
        BEHAVIOR_ID: GOV_109
        BEHAVIOR: BEHAVIOR_ID: GOV_065
        """
        from apps.backend.utils.governance import GovernanceEngine, GovernancePolicy

        engine = GovernanceEngine()
        allow_policy = GovernancePolicy(
            name="allow_policy",
            rules={"allow_rule": {"condition": "True", "action": "allow"}},
        )
        deny_policy = GovernancePolicy(
            name="deny_policy",
            rules={"deny_rule": {"condition": "True", "action": "deny"}},
        )
        engine.register_policy(allow_policy)
        engine.register_policy(deny_policy)

        context = {"user": "test", "resource": "test", "action": "read"}
        decision = engine.make_decision(context)

        assert decision["allowed"] is False

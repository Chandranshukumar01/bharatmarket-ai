"""Tests for access decision logic.

BEHAVIOR: Allow/deny decisions based on context and rules
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
"""

import pytest


class TestAccessAllowDecisions:
    """Access is allowed when rules match."""

    def test_admin_role_gets_full_access(self, admin_context):
        """
        BEHAVIOR_ID: GOV_089
        BEHAVIOR: BEHAVIOR_ID: GOV_045
        """
        from apps.backend.utils.governance import GovernanceEngine, GovernancePolicy

        engine = GovernanceEngine()
        policy = GovernancePolicy(
            name="access_control",
            rules={
                "admin_full_access": {
                    "condition": "context.user.role == 'admin'",
                    "action": "allow",
                    "priority": 1,
                }
            },
        )
        engine.register_policy(policy)

        decision = engine.make_decision(admin_context)

        assert decision["allowed"] is True

    def test_user_role_gets_limited_access(self, user_context):
        """
        BEHAVIOR_ID: GOV_090
        BEHAVIOR: BEHAVIOR_ID: GOV_046
        """
        from apps.backend.utils.governance import GovernanceEngine, GovernancePolicy

        engine = GovernanceEngine()
        policy = GovernancePolicy(
            name="access_control",
            rules={
                "user_read_access": {
                    "condition": "context.user.role == 'user' and context.action == 'read'",
                    "action": "allow",
                    "priority": 2,
                }
            },
        )
        engine.register_policy(policy)

        decision = engine.make_decision(user_context)

        assert decision["allowed"] is True


class TestAccessDenyDecisions:
    """Access is denied when no rules match or explicit deny."""

    def test_user_delete_action_is_denied(self, user_context):
        """
        BEHAVIOR_ID: GOV_091
        BEHAVIOR: BEHAVIOR_ID: GOV_047
        """
        from apps.backend.utils.governance import GovernanceEngine, GovernancePolicy

        engine = GovernanceEngine()
        policy = GovernancePolicy(
            name="access_control",
            rules={
                "deny_user_delete": {
                    "condition": "context.user.role == 'user' and context.action == 'delete'",
                    "action": "deny",
                    "priority": 1,
                }
            },
        )
        engine.register_policy(policy)

        user_delete_context = {**user_context, "action": "delete"}
        decision = engine.make_decision(user_delete_context)

        assert decision["allowed"] is False

    def test_unknown_role_gets_no_access(self):
        """
        BEHAVIOR_ID: GOV_092
        BEHAVIOR: BEHAVIOR_ID: GOV_048
        """
        from apps.backend.utils.governance import GovernanceEngine, GovernancePolicy

        engine = GovernanceEngine()
        policy = GovernancePolicy(
            name="access_control",
            rules={
                "admin_only": {
                    "condition": "context.user.role == 'admin'",
                    "action": "allow",
                    "priority": 1,
                }
            },
        )
        engine.register_policy(policy)

        unknown_context = {"user": {"role": "guest"}, "action": "read"}
        decision = engine.make_decision(unknown_context)

        assert decision["allowed"] is False

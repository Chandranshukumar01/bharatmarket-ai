"""Tests for policy rule validation.

BEHAVIOR: Rule structure validation and invalid rule rejection
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
"""

import pytest


class TestValidRuleStructure:
    """Valid rules pass validation."""

    def test_rule_with_condition_action_priority_is_valid(self):
        """
        BEHAVIOR_ID: GOV_118
        BEHAVIOR: BEHAVIOR_ID: GOV_074
        """
        from apps.backend.utils.governance import GovernancePolicy

        policy = GovernancePolicy()
        valid_rule = {
            "condition": "user.role == 'admin'",
            "action": "allow",
            "priority": 1,
        }

        assert policy.validate_rule(valid_rule) is True

    def test_rule_with_name_is_valid(self):
        """
        BEHAVIOR_ID: GOV_119
        BEHAVIOR: BEHAVIOR_ID: GOV_075
        """
        from apps.backend.utils.governance import GovernancePolicy

        policy = GovernancePolicy()
        named_rule = {
            "name": "admin_rule",
            "condition": "user.role == 'admin'",
            "action": "allow",
            "priority": 1,
        }

        assert policy.validate_rule(named_rule) is True


class TestInvalidRuleRejection:
    """Invalid rules are rejected."""

    def test_rule_without_condition_is_invalid(self):
        """
        BEHAVIOR_ID: GOV_120
        BEHAVIOR: BEHAVIOR_ID: GOV_076
        """
        from apps.backend.utils.governance import GovernancePolicy

        policy = GovernancePolicy()
        invalid_rule = {"action": "allow", "priority": 1}

        assert policy.validate_rule(invalid_rule) is False

    def test_rule_with_only_condition_is_valid(self):
        """
        BEHAVIOR_ID: GOV_121
        BEHAVIOR: BEHAVIOR_ID: GOV_077
        """
        from apps.backend.utils.governance import GovernancePolicy

        policy = GovernancePolicy()
        condition_only_rule = {"condition": "user.role == 'admin'", "priority": 1}

        assert policy.validate_rule(condition_only_rule) is True

    def test_rule_with_negative_priority_is_invalid(self):
        """
        BEHAVIOR_ID: GOV_122
        BEHAVIOR: BEHAVIOR_ID: GOV_078
        """
        from apps.backend.utils.governance import GovernancePolicy

        policy = GovernancePolicy()
        invalid_rule = {
            "condition": "user.role == 'admin'",
            "action": "allow",
            "priority": -1,
        }

        assert policy.validate_rule(invalid_rule) is False

    def test_rule_with_zero_priority_is_valid(self):
        """
        BEHAVIOR_ID: GOV_123
        BEHAVIOR: BEHAVIOR_ID: GOV_079
        """
        from apps.backend.utils.governance import GovernancePolicy

        policy = GovernancePolicy()
        zero_priority_rule = {
            "condition": "True",
            "action": "allow",
            "priority": 0,
        }

        assert policy.validate_rule(zero_priority_rule) is True

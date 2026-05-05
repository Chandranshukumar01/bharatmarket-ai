"""Tests for policy initialization.

BEHAVIOR: Policy object creation with defaults and custom settings
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
"""

import pytest


class TestPolicyDefaultInitialization:
    """Policy initializes with sensible defaults."""

    def test_policy_has_required_fields(self):
        """
        BEHAVIOR_ID: GOV_114
        BEHAVIOR: BEHAVIOR_ID: GOV_070
        """
        from apps.backend.utils.governance import GovernancePolicy

        policy = GovernancePolicy()

        assert policy.name is not None
        assert policy.version is not None
        assert policy.rules is not None
        assert policy.enforcement_level is not None
        assert policy.is_active is False  # Default is inactive

    def test_policy_defaults_are_valid(self):
        """
        BEHAVIOR_ID: GOV_115
        BEHAVIOR: BEHAVIOR_ID: GOV_071
        """
        from apps.backend.utils.governance import GovernancePolicy

        policy = GovernancePolicy()

        assert policy.is_active is False  # Policies start inactive
        assert policy.enforcement_level == "standard"


class TestPolicyCustomInitialization:
    """Policy accepts custom configuration."""

    def test_policy_accepts_custom_name_and_version(self, sample_policy_rules):
        """
        BEHAVIOR_ID: GOV_116
        BEHAVIOR: BEHAVIOR_ID: GOV_072
        """
        from apps.backend.utils.governance import GovernancePolicy

        policy = GovernancePolicy(
            name="custom_policy",
            version="2.0",
            rules=sample_policy_rules,
            enforcement_level="strict",
            description="Custom governance policy",
        )

        assert policy.name == "custom_policy"
        assert policy.version == "2.0"
        assert policy.enforcement_level == "strict"
        assert policy.description == "Custom governance policy"

    def test_policy_stores_rules_dict(self, sample_policy_rules):
        """
        BEHAVIOR_ID: GOV_117
        BEHAVIOR: BEHAVIOR_ID: GOV_073
        """
        from apps.backend.utils.governance import GovernancePolicy

        policy = GovernancePolicy(rules=sample_policy_rules)

        assert policy.rules == sample_policy_rules
        assert "data_access" in policy.rules
        assert policy.rules["data_access"]["encryption_required"] is True

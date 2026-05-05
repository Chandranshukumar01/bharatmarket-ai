"""Shared fixtures for governance tests.

NO EXTERNAL DEPS - Pure Python fixtures only.
"""

from datetime import datetime

import pytest


@pytest.fixture
def sample_policy_rules():
    """Sample policy rules for testing."""
    return {
        "data_access": {
            "required_roles": ["admin", "data_analyst"],
            "max_retention_days": 365,
            "encryption_required": True,
        },
        "api_usage": {"rate_limit": 1000, "burst_limit": 100, "quota_window": 3600},
    }


@pytest.fixture
def valid_rule():
    """A valid policy rule."""
    return {
        "name": "test_rule",
        "condition": "user.role == 'admin'",
        "action": "allow",
        "priority": 1,
    }


@pytest.fixture
def admin_context():
    """Admin user context for access decisions."""
    return {
        "user": {"role": "admin", "id": "admin1"},
        "resource": "sensitive_data",
        "action": "delete",
    }


@pytest.fixture
def user_context():
    """Regular user context for access decisions."""
    return {
        "user": {"role": "user", "id": "user1"},
        "resource": "public_data",
        "action": "read",
    }


@pytest.fixture
def audit_entry():
    """Sample audit trail entry."""
    return {
        "timestamp": datetime.now(),
        "user": "user1",
        "action": "data_access",
        "resource": "sensitive_data",
        "result": "allowed",
    }

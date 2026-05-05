"""
Quality control test fixtures.
"""

from datetime import datetime
from unittest.mock import MagicMock

import pytest


@pytest.fixture
def mock_violation():
    """Provide a mock quality violation."""
    return MagicMock(
        component="test_component",
        violation_type="test_violation",
        severity="high",
        description="Test violation for unit tests",
        timestamp=datetime.now(),
        metrics={"error_rate": 0.15},
        suggested_action=None,
    )


@pytest.fixture
def mock_decision():
    """Provide a mock control decision."""
    return MagicMock(
        violation=None,
        action=None,
        reason="Test decision",
        executed_at=datetime.now(),
        success=False,
        human_required=False,
        execution_details={},
    )


@pytest.fixture
def mock_override_record():
    """Provide a mock override record."""
    return MagicMock(
        override_id="OVR-20240101-120000-D123456",
        decision_id="D123456",
        created_at=datetime.now(),
        original_decision="block",
        original_action="block_release",
        override_decision="allow",
        override_action="approve",
        reason="Test override",
        business_justification="Test justification",
        risk_assessment="Low risk",
        requested_by="test_engineer",
        requester_role="engineer",
        approved_by=None,
        approved_at=None,
        scope="temporary",
        status=None,
        expires_at=None,
        used_at=None,
        audit_hash="abc123",
        related_incident=None,
        revoked_by=None,
        revoked_at=None,
        revocation_reason=None,
    )

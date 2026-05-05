"""Shared fixtures for email integration tests.

INTEGRATION DISCIPLINE:
- Real BudgetManager interaction
- Resend API mocked (prevents actual email sends)
- Deterministic test data
- One flow per test file

V5 FIX: Now uses shared fixtures from tests.fixtures.mocks
"""

import pytest

# Import shared fixtures to eliminate Ghost Utility redundancy


@pytest.fixture
def email_service():
    """Email service instance."""
    from apps.backend.domain.communication.email import EmailService

    return EmailService()


# Note: sample_campaign_data and sample_weekly_stats now imported from shared fixtures

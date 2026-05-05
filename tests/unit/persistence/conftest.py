"""Shared fixtures for persistence unit tests.

NO DB ACCESS - All fixtures use mocks.

V5 FIX: Now uses shared fixtures from tests.fixtures.mocks
"""

import pytest
from unittest.mock import AsyncMock, MagicMock

# Import shared fixtures to eliminate Ghost Utility redundancy
from tests.fixtures.mocks.standard import (
    mock_db_session,
    mock_session_cm,
    mock_execute_result,
)


# Re-export shared fixtures
__all__ = [
    "mock_db_session",
    "mock_session_cm",
    "mock_execute_result",
    "sample_campaign_payload",
    "sample_campaign_result",
]


@pytest.fixture
def sample_campaign_payload():
    """Sample campaign payload."""
    return {
        "city": "Mumbai",
        "festival": "Diwali",
        "business_type": "Retail",
        "budget": 10000,
        "language": "Hindi",
    }


@pytest.fixture
def sample_campaign_result():
    """Sample campaign result data."""
    return {
        "message": "Campaign generated",
        "cultural_score": 0.85,
        "expected_roi": 2.5,
        "draft": {"key": "value"},
        "validation": {"valid": True},
    }

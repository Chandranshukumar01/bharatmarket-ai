"""
DB Repository test fixtures.

V5 FIX: Now uses shared fixtures from tests.fixtures.mocks
"""

import pytest
from datetime import datetime, UTC, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

# Import shared fixtures to eliminate Ghost Utility redundancy
from tests.fixtures.mocks.standard import (
    mock_db_session,
    mock_execute_result as mock_query_result,
)


# Note: mock_query_result imported from shared fixtures as alias of mock_execute_result
# Shared fixture already has all needed attributes


@pytest.fixture
def sample_campaign():
    """Provide a sample campaign for testing."""
    campaign = MagicMock()
    campaign.id = uuid4()
    campaign.user_id = "user-123"
    campaign.name = "Test Campaign"
    campaign.city = "Mumbai"
    campaign.festival = "Diwali"
    campaign.created_at = datetime.now(UTC)
    campaign.updated_at = datetime.now(UTC)
    return campaign


@pytest.fixture
def sample_grievance_ticket():
    """Provide a sample grievance ticket for testing."""
    ticket = MagicMock()
    ticket.id = "GRV-20240101-123456"
    ticket.user_id = "user-456"
    ticket.category = "access"
    ticket.status = "OPEN"
    ticket.sla_deadline = datetime.now(UTC) + timedelta(days=7)
    ticket.description = "Test grievance description"
    ticket.created_at = datetime.now(UTC)
    return ticket

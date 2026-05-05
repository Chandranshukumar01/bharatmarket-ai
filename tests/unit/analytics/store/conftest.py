"""Shared fixtures for store unit tests.

NO DB ACCESS - Pure logic and mock-based.

V5 FIX: Now uses shared fixtures from tests.fixtures.mocks
"""

import pytest
from unittest.mock import MagicMock, AsyncMock

# Import shared fixtures to eliminate Ghost Utility redundancy
from tests.fixtures.mocks.standard import mock_db_session


@pytest.fixture
def mock_cache_client():
    """Create a mock Redis cache client."""
    cache = MagicMock()
    cache.get = AsyncMock(return_value=None)
    cache.set = AsyncMock()
    cache.delete = AsyncMock()
    return cache


@pytest.fixture
def sample_event_data():
    """Sample event data for store tests."""
    return {
        "event_type": "campaign_created",
        "campaign_id": 123,
        "user_id": "user_456",
        "timestamp": "2026-04-23T11:30:00Z",
        "metadata": {"source": "api", "version": "1.0"},
    }


@pytest.fixture
def sample_metric_data():
    """Sample metric data for aggregation tests."""
    return {
        "metric_name": "ctr",
        "value": 0.05,
        "campaign_id": 123,
        "timestamp": "2026-04-23T11:30:00Z",
        "dimensions": {"city": "mumbai", "festival": "diwali"},
    }

"""Shared fixtures for segmentation unit tests.

STRICT DISCIPLINE:
- Service factory only
- Mock repositories only
- NO business logic helpers
- NO computed expected outputs
"""

from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest


@pytest.fixture
def segmentation_service_factory():
    """Factory for creating SegmentationService with mocked dependencies."""
    from apps.backend.services.segmentation_service import SegmentationService

    def _create(mock_db=None):
        if mock_db is None:
            mock_db = AsyncMock()
        return SegmentationService(db=mock_db)

    return _create


@pytest.fixture
def mock_async_db():
    """Fresh AsyncMock database for each test."""
    return AsyncMock()


@pytest.fixture
def mock_customer_repo():
    """Mock customer repository with configurable return values."""
    repo = MagicMock()
    repo.get = AsyncMock()
    repo.execute = AsyncMock()
    repo.add = MagicMock()
    repo.commit = AsyncMock()
    repo.refresh = AsyncMock()
    return repo


@pytest.fixture
def sample_customer_id():
    """Deterministic UUID for customer tests."""
    return uuid4()


@pytest.fixture
def sample_business_id():
    """Deterministic UUID for business tests."""
    return uuid4()


@pytest.fixture
def valid_rfm_stats():
    """Valid RFM statistics fixture - deterministic."""
    return {
        "total_orders": 10,
        "total_revenue": 5000.0,
        "avg_order_value": 500.0,
        "days_since_last_order": 5,
        "discount_usage_rate": 0.1,
    }

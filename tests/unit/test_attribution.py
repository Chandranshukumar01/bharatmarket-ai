from datetime import datetime, timedelta
from unittest.mock import patch

import pytest

from apps.backend.services.attribution_service import AttributionService


@pytest.fixture
def mock_journey():
    return {
        "touchpoints": [
            {
                "id": "c1",
                "name": "Campaign 1",
                "timestamp": (datetime.utcnow() - timedelta(days=10)).isoformat(),
                "score": 0.8,
            },
            {
                "id": "c2",
                "name": "Campaign 2",
                "timestamp": (datetime.utcnow() - timedelta(days=5)).isoformat(),
                "score": 0.4,
            },
        ],
        "purchases": [
            {
                "id": "p1",
                "amount": 1000,
                "timestamp": datetime.utcnow().isoformat(),
                "product": "Product 1",
            }
        ],
    }


@pytest.mark.asyncio
async def test_linear_attribution(mock_journey):
    service = AttributionService()
    with patch.object(service, "get_customer_journey", return_value=mock_journey):
        results = await service.calculate_attribution("test_cust", model="linear")
        assert len(results) == 2
        assert results[0]["credit"] == 0.5
        assert results[0]["attributed_revenue"] == 500
        assert results[1]["credit"] == 0.5
        assert results[1]["attributed_revenue"] == 500


@pytest.mark.asyncio
async def test_position_attribution(mock_journey):
    service = AttributionService()
    with patch.object(service, "get_customer_journey", return_value=mock_journey):
        results = await service.calculate_attribution("test_cust", model="position")
        # For 2 touchpoints, it should be 50/50 according to the logic
        assert len(results) == 2
        assert results[0]["credit"] == 0.5
        assert results[1]["credit"] == 0.5


@pytest.mark.asyncio
async def test_data_driven_attribution(mock_journey):
    service = AttributionService()
    with patch.object(service, "get_customer_journey", return_value=mock_journey):
        results = await service.calculate_attribution("test_cust", model="data_driven")
        # 0.8 and 0.4 -> total 1.2
        # c1: 0.8 / 1.2 = 0.666...
        # c2: 0.4 / 1.2 = 0.333...
        assert results[0]["credit"] == pytest.approx(0.6666, 0.001)
        assert results[1]["credit"] == pytest.approx(0.3333, 0.001)
        assert results[0]["attributed_revenue"] == pytest.approx(666.66, 0.1)

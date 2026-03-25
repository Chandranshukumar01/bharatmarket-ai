"""Targeted coverage for attribution_service.py."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from backend.services.attribution_service import AttributionService, get_attribution_service


class TestAttributionServiceCoverage:

    @pytest.mark.asyncio
    async def test_get_customer_journey_success(self):
        service = AttributionService()
        mock_driver = MagicMock()
        mock_session = MagicMock()
        mock_result = MagicMock()
        mock_result.single.return_value = {
            "touchpoints": [{"id": "c1", "name": "Camp 1", "timestamp": "2024-01-01T10:00:00Z", "score": 0.5}],
            "purchases": [{"id": "p1", "amount": 1000.0, "timestamp": "2024-01-01T12:00:00Z", "product": "Pro 1"}]
        }
        mock_session.run.return_value = mock_result
        mock_driver.session.return_value.__enter__.return_value = mock_session
        service.driver = mock_driver
        
        journey = await service.get_customer_journey("cust123")
        assert len(journey["touchpoints"]) == 1
        assert journey["purchases"][0]["amount"] == 1000.0

    @pytest.mark.asyncio
    async def test_calculate_attribution_linear(self):
        service = AttributionService()
        journey = {
            "touchpoints": [
                {"id": "c1", "name": "C1", "timestamp": "2024-01-01T10:00:00Z", "score": 0.5},
                {"id": "c2", "name": "C2", "timestamp": "2024-01-01T11:00:00Z", "score": 0.5}
            ],
            "purchases": [{"amount": 100.0, "timestamp": "2024-01-01T12:00:00Z"}]
        }
        
        with patch.object(service, 'get_customer_journey', return_value=journey):
            attributions = await service.calculate_attribution("cust123", model="linear")
            assert len(attributions) == 2
            assert attributions[0]["credit"] == 0.5
            assert attributions[0]["attributed_revenue"] == 50.0

    @pytest.mark.asyncio
    async def test_calculate_attribution_position(self):
        service = AttributionService()
        journey = {
            "touchpoints": [
                {"id": "c1", "name": "C1", "timestamp": "T1", "score": 0.5},
                {"id": "c2", "name": "C2", "timestamp": "T2", "score": 0.5},
                {"id": "c3", "name": "C3", "timestamp": "T3", "score": 0.5}
            ],
            "purchases": [{"amount": 100.0, "timestamp": "T4"}]
        }
        
        with patch.object(service, 'get_customer_journey', return_value=journey):
            attributions = await service.calculate_attribution("cust123", model="position")
            # 40% first, 40% last, 20% middle
            assert attributions[0]["credit"] == 0.4
            assert attributions[1]["credit"] == 0.2
            assert attributions[2]["credit"] == 0.4

    @pytest.mark.asyncio
    async def test_get_campaign_revenue_impact(self):
        service = AttributionService()
        mock_driver = MagicMock()
        mock_session = MagicMock()
        mock_result = MagicMock()
        mock_result.single.return_value = {"total_potential_revenue": 1000.0}
        mock_session.run.return_value = mock_result
        mock_driver.session.return_value.__enter__.return_value = mock_session
        service.driver = mock_driver
        
        impact = await service.get_campaign_revenue_impact("camp_1")
        assert impact["linear"] == 800.0
        assert impact["data_driven"] == 900.0

    def test_get_attribution_service(self):
        with patch("backend.services.attribution_service.get_neo4j_driver"):
            s = get_attribution_service()
            assert isinstance(s, AttributionService)

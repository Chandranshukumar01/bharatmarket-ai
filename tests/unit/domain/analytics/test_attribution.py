"""
Unit Tests: Attribution Service - Revenue attribution models
"""

from datetime import datetime
from unittest import mock

import pytest


class TestAttributionServiceUnit:
    @pytest.fixture
    def service_with_mock(self):
        driver = mock.MagicMock()
        with mock.patch(
            "backend.domain.analytics.attribution.get_neo4j_driver", return_value=driver
        ):
            from backend.domain.analytics.attribution import AttributionService

            svc = AttributionService()
            yield svc, driver

    @pytest.mark.asyncio
    async def test_linear_model_basic(self, service_with_mock):
        """
        BEHAVIOR_ID: ATTRIB_FIX_01
        Test linear model attribution calculation.
        """
        service, driver = service_with_mock
        # Setup mock return
        session = driver.session.return_value.__enter__()
        session.run.return_value.single.return_value = {
            "touchpoints": [
                {"id": "c1", "name": "Ad", "timestamp": datetime.now().isoformat(), "score": 10}
            ],
            "purchases": [{"id": "p1", "amount": 100.0, "timestamp": datetime.now().isoformat()}],
        }

        result = await service.calculate_attribution("cust_1", model="linear")
        assert len(result) == 1
        assert result[0]["credit"] == 1.0

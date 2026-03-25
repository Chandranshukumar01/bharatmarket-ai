"""Targeted coverage for ab_testing.py."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
import uuid
from backend.services.ab_testing import ABTestingService


class TestABTestingCoverage:

    @pytest.mark.asyncio
    async def test_create_test_success(self):
        mock_db = AsyncMock()
        service = ABTestingService(mock_db)
        business_id = uuid.uuid4()
        variants = [{"name": "A", "traffic_weight": 0.5}, {"name": "B", "traffic_weight": 0.5}]
        
        # We need to mock the ABTest return from the constructor if we want to check attributes
        with patch("backend.services.ab_testing.ABTest") as mock_at_cls:
            mock_test_instance = MagicMock()
            mock_test_instance.name = "Test 1"
            mock_at_cls.return_value = mock_test_instance
            
            test = await service.create_test(business_id, "Test 1", variants)
            assert test.name == "Test 1"
            assert mock_db.add.called
            assert mock_db.commit.called

    @pytest.mark.asyncio
    async def test_get_active_tests(self):
        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars().all.return_value = []
        mock_db.execute.return_value = mock_result
        
        service = ABTestingService(mock_db)
        tests = await service.get_active_tests(uuid.uuid4())
        assert isinstance(tests, list)

    @pytest.mark.asyncio
    async def test_record_event_impression(self):
        mock_db = AsyncMock()
        mock_variant = MagicMock()
        mock_variant.impressions = 10
        mock_db.get.return_value = mock_variant
        
        service = ABTestingService(mock_db)
        await service.record_event(uuid.uuid4(), uuid.uuid4(), "impression")
        assert mock_variant.impressions == 11
        assert mock_db.commit.called

    @pytest.mark.asyncio
    async def test_get_test_results_success(self):
        mock_db = AsyncMock()
        mock_test = MagicMock()
        mock_test.name = "Test 1"
        mock_test.status = "active"
        
        variant_id = uuid.uuid4()
        mock_variant = MagicMock()
        mock_variant.id = variant_id
        mock_variant.name = "V1"
        mock_variant.impressions = 100
        mock_variant.conversions = 10
        mock_variant.total_conversion_value = 1000.0
        
        mock_db.get.return_value = mock_test
        mock_result = MagicMock()
        mock_result.scalars().all.return_value = [mock_variant]
        mock_db.execute.return_value = mock_result
        
        service = ABTestingService(mock_db)
        results = await service.get_test_results(uuid.uuid4())
        assert results["name"] == "Test 1"
        assert len(results["variants"]) == 1
        assert results["variants"][0]["conversion_rate"] == 0.1

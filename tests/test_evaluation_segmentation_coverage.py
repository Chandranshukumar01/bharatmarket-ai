"""Targeted coverage for evaluation.py and segmentation_service.py."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from backend.services.evaluation import (
    cultural_safety_score,
    compare_campaign_to_experts,
    _normalize_key,
    _normalize_festival
)
from backend.services.segmentation_service import SegmentationService


class TestEvaluationCoverage:

    def test_normalize_key(self):
        assert _normalize_key("  TEST  ") == "test"
        assert _normalize_key(None) == ""

    def test_normalize_festival(self):
        assert _normalize_festival("diwali_2024") == "diwali"
        assert _normalize_festival("holi") == "holi"

    def test_cultural_safety_score_calls_validation(self):
        with patch("backend.services.evaluation.load_cities", return_value={"jaipur": {}}), \
             patch("backend.services.evaluation.evaluate_cultural_safety") as mock_eval:
            mock_eval.return_value = {"score": 1.0}
            result = cultural_safety_score(text="test", city="Jaipur")
            assert result["score"] == 1.0
            assert mock_eval.called

    def test_compare_campaign_to_experts_no_examples(self):
        with patch("backend.services.evaluation.load_expert_campaigns", return_value=[]):
            result = compare_campaign_to_experts(
                text="test", city="jaipur", festival="diwali",
                business_type="retail", language="hindi"
            )
            assert result["similarity_score"] == 0.0
            assert "No expert campaigns available" in result["warnings"][0]

    def test_compare_campaign_to_experts_match(self):
        experts = [
            {"id": "1", "text": "expert text", "city": "jaipur", "festival": "diwali", "business_type": "retail", "language": "hindi"}
        ]
        result = compare_campaign_to_experts(
            text="expert text", city="jaipur", festival="diwali",
            business_type="retail", language="hindi",
            expert_examples=experts
        )
        assert result["similarity_score"] == 1.0
        assert result["best_match"]["id"] == "1"


class TestSegmentationServiceCoverage:

    @pytest.mark.asyncio
    async def test_get_segment_customers(self):
        mock_db = MagicMock()
        mock_result = MagicMock()
        mock_result.scalars().all.return_value = [{"id": "cust1"}]
        mock_db.execute = AsyncMock(return_value=mock_result)
        
        service = SegmentationService(mock_db)
        customers = await service.get_segment_customers(uuid4())
        assert len(customers) == 1

    @pytest.mark.asyncio
    async def test_get_customer_segments(self):
        mock_db = MagicMock()
        mock_result = MagicMock()
        mock_result.scalars().all.return_value = [{"id": "seg1"}]
        mock_db.execute = AsyncMock(return_value=mock_result)
        
        service = SegmentationService(mock_db)
        segments = await service.get_customer_segments(uuid4())
        assert len(segments) == 1

    @pytest.mark.asyncio
    async def test_get_segment_analytics(self):
        mock_db = MagicMock()
        # Mocking db.get
        mock_db.get = AsyncMock(return_value=MagicMock(name="Champions", total_campaigns_sent=5, avg_open_rate=0.4, avg_click_rate=0.1, avg_conversion_rate=0.05))
        
        # Mocking execute for stats query
        mock_stats = MagicMock()
        mock_stats.total_customers = 100
        mock_stats.avg_revenue = 500.0
        mock_stats.total_revenue = 50000.0
        mock_stats.avg_aov = 150.0
        mock_db.execute = AsyncMock(return_value=MagicMock(one=lambda: mock_stats))
        
        service = SegmentationService(mock_db)
        analytics = await service.get_segment_analytics(uuid4())
        assert analytics["customer_count"] == 100
        assert analytics["avg_order_value"] == 150.0

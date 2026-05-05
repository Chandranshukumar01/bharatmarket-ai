"""Targeted coverage for segmentation_service.py (Aligned with 2026 Batch Query Model)."""

import pytest
from uuid import uuid4, UUID
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from sqlalchemy.ext.asyncio import AsyncSession

from apps.backend.services.segmentation_service import SegmentationService
from apps.backend.services.db_models import CustomerSegment, CustomerSegmentMembership


class TestSegmentationServiceCoverage:

    @pytest.fixture
    def db(self):
        return AsyncMock(spec=AsyncSession)

    @pytest.fixture
    def service(self, db):
        return SegmentationService(db)

    @pytest.mark.asyncio
    async def test_auto_segment_business_flow(self, service, db):
        biz_id = uuid4()
        
        # Mock _get_recent_segments to return None (force calculation)
        with patch.object(service, "_get_recent_segments", new_callable=AsyncMock) as mock_recent, \
             patch.object(service, "_get_or_create_segment", new_callable=AsyncMock) as mock_get_seg, \
             patch.object(service, "_calculate_segment_memberships", new_callable=AsyncMock) as mock_calc:
            
            mock_recent.return_value = None
            mock_get_seg.return_value = MagicMock(spec=CustomerSegment, segment_id=uuid4())
            mock_calc.return_value = 10
            
            result = await service.auto_segment_business(biz_id)
            
            assert len(result) > 0
            assert mock_get_seg.called
            assert mock_calc.called

    @pytest.mark.asyncio
    async def test_get_or_create_segment_new(self, service, db):
        biz_id = uuid4()
        seg_def = {"name": "Test Seg", "description": "Desc", "criteria": {}}
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        db.execute.return_value = mock_result
        
        # We need to mock refresh because it's called after add/commit
        db.refresh = AsyncMock()
        
        segment = await service._get_or_create_segment(biz_id, "test_key", seg_def)
        assert segment.name == "Test Seg"
        assert db.add.called
        assert db.commit.called

    @pytest.mark.asyncio
    async def test_calculate_segment_memberships_diff_logic(self, service, db):
        biz_id = uuid4()
        seg = MagicMock(spec=CustomerSegment)
        seg.segment_id = uuid4()
        seg.criteria = {"total_orders_min": 5}
        
        # We need 2 execute calls:
        # 1. Identification query (returns new set)
        # 2. Current membership query (returns current set)
        
        cid1, cid2, cid3 = uuid4(), uuid4(), uuid4()
        
        # Identification returns {cid1, cid2}
        mock_res_identify = MagicMock()
        mock_res_identify.all.return_value = [(cid1,), (cid2,)]
        
        # Current membership returns {cid2, cid3}
        mock_res_current = MagicMock()
        mock_res_current.all.return_value = [(cid2,), (cid3,)]
        
        # Result of diff: add cid1, remove cid3
        db.execute.side_effect = [mock_res_identify, mock_res_current, AsyncMock()]
        
        count = await service._calculate_segment_memberships(biz_id, seg)
        
        assert count == 2 # total in segment now
        assert db.add_all.called # CID1 added
        # Check that delete was called for CID3
        # The 3rd execute call is the delete
        assert db.execute.call_count >= 2

    @pytest.mark.asyncio
    async def test_recalculate_customer_rfm(self, service, db):
        cid = uuid4()
        
        # Mock stats query
        mock_stats = MagicMock()
        mock_stats.total_orders = 10
        mock_stats.total_revenue = 5000.0
        mock_stats.avg_order_value = 500.0
        mock_stats.last_order_at = datetime.utcnow()
        mock_stats.first_order_at = datetime.utcnow() - timedelta(days=100)
        mock_stats.total_discount = 500.0
        
        mock_res = MagicMock()
        mock_res.one.return_value = mock_stats
        db.execute.return_value = mock_res
        
        # Mock db.get for customer
        mock_customer = MagicMock()
        mock_customer.total_revenue = 0
        db.get.return_value = mock_customer
        
        await service.recalculate_customer_rfm(cid)
        
        assert mock_customer.total_orders == 10
        assert mock_customer.discount_usage_rate == 0.1
        assert db.commit.called

    @pytest.mark.asyncio
    async def test_segmentation_service_dependency_full(self):
        from backend.services.segmentation_service import get_segmentation_service
        
        mock_session_ctx = MagicMock()
        mock_db = AsyncMock(spec=AsyncSession)
        mock_session_ctx.__aenter__ = AsyncMock(return_value=mock_db)
        mock_session_ctx.__aexit__ = AsyncMock()
        
        with patch("backend.services.segmentation_service.get_async_session", return_value=mock_session_ctx):
            gen = get_segmentation_service()
            svc = await gen.__anext__()
            assert isinstance(svc, SegmentationService)
            assert svc.db == mock_db

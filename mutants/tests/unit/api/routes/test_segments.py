"""Tests for segments.py (backend/api/routes/segments.py).

Customer Segmentation API Routes tests.
"""
import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from fastapi import HTTPException
from uuid import UUID
from datetime import datetime

from backend.api.routes.segments import (
    router,
    auto_segment_customers,
    list_segments,
)
from backend.models.segmentation import (
    AutoSegmentRequest,
    CustomerSegmentResponse,
    SegmentCriteria,
)


@pytest.mark.unit
def test_auto_segment_request_model():
    """Test AutoSegmentRequest model."""
    request = AutoSegmentRequest(
        force_recalculation=True
    )
    
    assert request.force_recalculation is True


@pytest.mark.unit
def test_customer_segment_response_model():
    """Test CustomerSegmentResponse model."""
    response = CustomerSegmentResponse(
        segment_id=UUID("12345678-1234-1234-1234-123456789abc"),
        business_id=UUID("12345678-1234-1234-1234-123456789def"),
        name="Champions",
        segment_type="auto",
        criteria=SegmentCriteria(total_orders_min=10),
        customer_count=150,
        estimated_revenue=50000.0,
        avg_customer_value=333.33,
        total_campaigns_sent=5,
        avg_open_rate=0.25,
        avg_click_rate=0.05,
        avg_conversion_rate=0.02,
        is_active=True,
        created_at=datetime.now(),
        updated_at=datetime.now(),
        last_calculated_at=datetime.now()
    )
    
    assert response.segment_id == UUID("12345678-1234-1234-1234-123456789abc")
    assert response.name == "Champions"
    assert response.customer_count == 150


@pytest.mark.unit
@pytest.mark.asyncio
@patch('backend.api.routes.segments.get_segmentation_service')
@patch('backend.api.routes.segments.get_current_business')
async def test_auto_segment_customers_success(mock_get_business, mock_get_service):
    """Test successful auto-segmentation."""
    mock_service = AsyncMock()
    
    # Create proper mock segment with all required fields
    mock_segment = CustomerSegmentResponse(
        segment_id=UUID("12345678-1234-1234-1234-123456789abc"),
        business_id=UUID("12345678-1234-1234-1234-123456789def"),
        name="Champions",
        segment_type="auto",
        criteria=SegmentCriteria(total_orders_min=10),
        customer_count=150,
        estimated_revenue=50000.0,
        avg_customer_value=333.33,
        total_campaigns_sent=5,
        avg_open_rate=0.25,
        avg_click_rate=0.05,
        avg_conversion_rate=0.02,
        is_active=True,
        created_at=datetime.now(),
        updated_at=datetime.now(),
        last_calculated_at=datetime.now()
    )
    
    mock_service.auto_segment_business.return_value = [mock_segment]
    mock_get_service.return_value = mock_service
    
    mock_get_business.return_value = UUID("12345678-1234-1234-1234-123456789abc")
    
    request = AutoSegmentRequest(force_recalculation=False)
    
    result = await auto_segment_customers(
        request=request,
        service=mock_service,
        business_id=UUID("12345678-1234-1234-1234-123456789abc")
    )
    
    assert len(result) == 1
    assert result[0].name == "Champions"


@pytest.mark.unit
@pytest.mark.asyncio
@patch('backend.api.routes.segments.get_segmentation_service')
@patch('backend.api.routes.segments.get_current_business')
async def test_auto_segment_customers_error(mock_get_business, mock_get_service):
    """Test auto-segmentation with error."""
    mock_service = AsyncMock()
    mock_service.auto_segment_business.side_effect = Exception("Segmentation failed")
    mock_get_service.return_value = mock_service
    
    mock_get_business.return_value = UUID("12345678-1234-1234-1234-123456789abc")
    
    request = AutoSegmentRequest(force_recalculation=False)
    
    with pytest.raises(HTTPException) as exc_info:
        await auto_segment_customers(
            request=request,
            service=mock_service,
            business_id=UUID("12345678-1234-1234-1234-123456789abc")
        )
    
    assert exc_info.value.status_code == 500


@pytest.mark.unit
@pytest.mark.asyncio
async def test_list_segments_success():
    """Test listing segments."""
    mock_service = AsyncMock()
    
    # Create proper mock segment with all required fields
    mock_segment = CustomerSegmentResponse(
        segment_id=UUID("12345678-1234-1234-1234-123456789abc"),
        business_id=UUID("12345678-1234-1234-1234-123456789def"),
        name="Champions",
        segment_type="auto",
        criteria=SegmentCriteria(total_orders_min=10),
        customer_count=150,
        estimated_revenue=50000.0,
        avg_customer_value=333.33,
        total_campaigns_sent=5,
        avg_open_rate=0.25,
        avg_click_rate=0.05,
        avg_conversion_rate=0.02,
        is_active=True,
        created_at=datetime.now(),
        updated_at=datetime.now(),
        last_calculated_at=datetime.now()
    )
    
    mock_service.auto_segment_business.return_value = [mock_segment]
    
    result = await list_segments(
        service=mock_service,
        business_id=UUID("12345678-1234-1234-1234-123456789abc"),
        include_inactive=False
    )
    
    assert len(result) == 1
    assert result[0].name == "Champions"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_list_segments_with_inactive():
    """Test listing segments including inactive."""
    mock_service = AsyncMock()
    mock_service.get_segments.return_value = []
    
    result = await list_segments(
        service=mock_service,
        business_id=UUID("12345678-1234-1234-1234-123456789abc"),
        include_inactive=True
    )
    
    assert result == []

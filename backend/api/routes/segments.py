"""Customer Segmentation API Routes.
Provides endpoints for segment management and customer grouping.
"""

from typing import List
from uuid import UUID
import logging

from fastapi import APIRouter, Depends, HTTPException, status

from backend.api.dependencies import get_current_business
from backend.models.segmentation import (
    AutoSegmentRequest,
    CustomerSegmentCreate,
    CustomerSegmentResponse,
    SegmentAnalytics,
)
from backend.services.db_models import CustomerSegment as SegmentModel
from backend.services.segmentation_service import (
    SegmentationService,
    get_segmentation_service,
)

router = APIRouter(prefix="/segments", tags=["Customer Segmentation"])
logger = logging.getLogger(__name__)


@router.post("/auto", response_model=List[CustomerSegmentResponse])
async def auto_segment_customers(
    request: AutoSegmentRequest,
    service: SegmentationService = Depends(get_segmentation_service),
    business_id: UUID = Depends(get_current_business),
):
    """Automatically segment all customers for the current business.

    Creates default RFM-based segments:
    - Champions, Loyal Customers, Potential Loyalists
    - New Customers, At Risk, Hibernating
    - Price Sensitive, Big Spenders, Bargain Hunters

    Returns the created/updated segments with customer counts.
    """
    try:
        segments = await service.auto_segment_business(
            business_id=business_id, force_recalculation=request.force_recalculation
        )
        return list(segments)
    except Exception as e:
        logger.exception("Segmentation failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Segmentation failed: {str(e)}",
        )


@router.get("/", response_model=List[CustomerSegmentResponse])
async def list_segments(
    service: SegmentationService = Depends(get_segmentation_service),
    business_id: UUID = Depends(get_current_business),
    include_inactive: bool = False,
    limit: int = 20,
    offset: int = 0,
):
    """List all segments for the current business.
    
    Args:
        limit: Maximum number of segments to return (default 20, max 100)
        offset: Number of segments to skip for pagination
    """
    # Validate pagination parameters
    if limit < 1:
        limit = 1
    if limit > 100:
        limit = 100
    if offset < 0:
        offset = 0
    
    try:
        # For simplicity in MVP, we just trigger auto_segment if none exist
        segments = await service.auto_segment_business(business_id)

        if not include_inactive:
            segments = [s for s in segments if s.is_active]

        # Apply pagination
        total_segments = len(segments)
        paginated_segments = segments[offset:offset + limit]
        
        return list(paginated_segments)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/", response_model=CustomerSegmentResponse, status_code=status.HTTP_201_CREATED
)
async def create_segment(
    segment_data: CustomerSegmentCreate,
    service: SegmentationService = Depends(get_segmentation_service),
    business_id: UUID = Depends(get_current_business),
):
    """Create a custom manual segment with specific criteria."""
    try:
        segment = await service.create_manual_segment(
            business_id=business_id,
            name=segment_data.name,
            description=segment_data.description or "",
            criteria=segment_data.criteria.model_dump(exclude_none=True),
        )
        return segment
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/{segment_id}", response_model=CustomerSegmentResponse)
async def get_segment(
    segment_id: UUID,
    service: SegmentationService = Depends(get_segmentation_service),
    business_id: UUID = Depends(get_current_business),
):
    """Get detailed information about a specific segment."""
    segment = await service.db.get(SegmentModel, segment_id)

    if not segment or segment.business_id != business_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Segment not found"
        )

    return segment


@router.get("/{segment_id}/customers", response_model=List[dict])
async def get_segment_customers(
    segment_id: UUID,
    limit: int = 100,
    offset: int = 0,
    service: SegmentationService = Depends(get_segmentation_service),
    business_id: UUID = Depends(get_current_business),
):
    """Get all customers in a segment."""
    # Verify segment ownership
    segment = await service.db.get(SegmentModel, segment_id)
    if not segment or segment.business_id != business_id:
        raise HTTPException(status_code=404, detail="Segment not found")

    customers = await service.get_segment_customers(segment_id, limit, offset)
    return [
        {
            "customer_id": str(c.id),
            "name": c.name,
            "email": c.email,
            "total_orders": c.total_orders,
            "total_revenue": float(c.total_revenue) if c.total_revenue else 0.0,
        }
        for c in customers
    ]


@router.get("/{segment_id}/analytics", response_model=SegmentAnalytics)
async def get_segment_analytics(
    segment_id: UUID,
    service: SegmentationService = Depends(get_segmentation_service),
    business_id: UUID = Depends(get_current_business),
):
    """Get performance analytics for a segment."""
    try:
        # Verify segment ownership
        segment = await service.db.get(SegmentModel, segment_id)
        if not segment or segment.business_id != business_id:
            raise HTTPException(status_code=404, detail="Segment not found")

        analytics = await service.get_segment_analytics(segment_id)
        return analytics
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

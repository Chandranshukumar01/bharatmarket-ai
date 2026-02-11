from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from datetime import datetime
from decimal import Decimal
from uuid import UUID


class SegmentCriteria(BaseModel):
    """Criteria for segment membership."""
    total_orders_min: Optional[int] = None
    total_orders_max: Optional[int] = None
    total_orders_exact: Optional[int] = None
    days_since_last_order_min: Optional[int] = None
    days_since_last_order_max: Optional[int] = None
    avg_order_value_min: Optional[float] = None
    avg_order_value_max: Optional[float] = None
    discount_usage_rate_min: Optional[float] = Field(None, ge=0, le=1)
    city_tier: Optional[List[int]] = None  # [1, 2, 3]
    languages: Optional[List[str]] = None  # ["hi", "en", "ta"]


class CustomerSegmentBase(BaseModel):
    """Base segment model."""
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    criteria: SegmentCriteria


class CustomerSegmentCreate(CustomerSegmentBase):
    """Create new segment."""
    segment_type: str = "manual"  # auto, manual, custom


class CustomerSegmentUpdate(BaseModel):
    """Update existing segment."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    criteria: Optional[SegmentCriteria] = None
    is_active: Optional[bool] = None


class CustomerSegmentResponse(CustomerSegmentBase):
    """Segment API response."""
    segment_id: UUID
    business_id: UUID
    segment_type: str
    customer_count: int
    estimated_revenue: Optional[float]
    avg_customer_value: Optional[float]
    total_campaigns_sent: int
    avg_open_rate: Optional[float]
    avg_click_rate: Optional[float]
    avg_conversion_rate: Optional[float]
    is_active: bool
    created_at: datetime
    updated_at: datetime
    last_calculated_at: Optional[datetime]

    class Config:
        from_attributes = True


class SegmentMembership(BaseModel):
    """Customer membership in segment."""
    membership_id: UUID
    customer_id: UUID
    segment_id: UUID
    match_score: float = Field(..., ge=0, le=1)
    match_reasons: List[str]
    added_at: datetime
    last_verified_at: datetime


class SegmentAnalytics(BaseModel):
    """Segment performance analytics."""
    segment_id: UUID
    segment_name: str
    customer_count: int
    total_revenue: float
    avg_customer_value: float
    avg_order_value: float
    campaign_performance: Dict[str, Any]


class AutoSegmentRequest(BaseModel):
    """Request auto-segmentation."""
    force_recalculation: bool = False


class SegmentComparisonRequest(BaseModel):
    """Compare multiple segments."""
    segment_ids: List[UUID] = Field(..., min_length=2, max_length=5)
    metrics: List[str] = ["customer_count", "avg_order_value", "conversion_rate"]

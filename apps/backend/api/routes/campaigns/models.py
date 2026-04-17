"""Campaign API Pydantic models."""

from __future__ import annotations

from pydantic import BaseModel, Field
from typing import Any, List, Optional


class CampaignGenerationRequest(BaseModel):
    """Request model for campaign generation."""

    user_id: Optional[str] = Field(
        None, description="Optional user ID for consent tracking"
    )
    city: str = Field(..., min_length=1, max_length=64, description="Target city")
    business_type: str = Field(
        ..., min_length=1, max_length=64, description="Business type"
    )
    festival: str = Field(..., min_length=1, max_length=128, description="Festival ID")
    budget: float = Field(..., gt=0, le=1_000_000, description="Campaign budget in INR")
    languages: List[str] = Field(
        default=["hindi"], min_length=1, max_length=4, description="Target languages"
    )
    channels: List[str] = Field(
        default=["whatsapp", "sms"],
        min_length=1,
        max_length=2,
        description="Marketing channels",
    )
    tone: str = Field(
        default="balanced",
        description="Campaign tone (traditional, modern, urgent, balanced)",
    )

    class Config:
        json_schema_extra = {
            "example": {
                "city": "jaipur",
                "business_type": "jewelry",
                "festival": "dhanteras_2024",
                "budget": 25000,
                "languages": ["hindi", "english"],
                "channels": ["whatsapp", "sms"],
            }
        }


class CampaignGenerationResponse(BaseModel):
    """Response model for campaign generation."""

    campaign_plan: dict
    templates: dict
    cultural_validation: dict
    expected_roi: Any = Field(default=0.0)


class CulturalValidationRequest(BaseModel):
    """Request model for cultural validation."""

    text: str = Field(
        ..., min_length=1, max_length=5000, description="Campaign text to validate"
    )
    city: str = Field(..., min_length=1, max_length=64, description="Target city")
    festival: str = Field(..., min_length=1, max_length=128, description="Festival ID")
    language: str = Field(
        ..., min_length=1, max_length=32, description="Language of the campaign text"
    )

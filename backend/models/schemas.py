from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class CampaignDraft(BaseModel):
    """Structured campaign content returned by the LLM."""

    whatsapp_text: str = Field(..., description="WhatsApp-ready campaign copy")
    sms_text: str = Field(..., description="Short SMS campaign copy")
    offer: str = Field(..., description="Offer headline or hook")
    cta: str = Field(..., description="Primary call-to-action")
    disclaimer: Optional[str] = Field(
        default="",
        description="Optional compliance disclaimer",
    )

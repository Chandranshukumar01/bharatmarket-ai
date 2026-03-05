"""Campaign API routes - refactored from monolithic campaigns.py."""

from __future__ import annotations

from fastapi import APIRouter, Response

from .analytics import router as analytics_router
from .generate import router as generate_router
from .models import CampaignGenerationRequest, CampaignGenerationResponse
from .templates import router as templates_router
from .validate import router as validate_router

router = APIRouter()

# Include sub-routers
router.include_router(analytics_router, tags=["campaign-analytics"])
router.include_router(generate_router, tags=["campaign-generation"])
router.include_router(templates_router, tags=["campaign-templates"])
router.include_router(validate_router, tags=["campaign-validation"])


# Alias POST / to /generate for backward compatibility with tests
@router.post("/", response_model=CampaignGenerationResponse, tags=["campaign-generation"])
async def create_campaign(request: CampaignGenerationRequest):
    """Alias for /generate - Create a new marketing campaign."""
    # Import here to avoid circular dependencies
    from .generate import generate_campaign
    return await generate_campaign(request)


# CORS preflight handler
@router.options("/")
async def campaigns_preflight():
    """Handle CORS preflight requests for campaigns endpoint."""
    return Response(
        status_code=200,
        headers={
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type, Authorization",
        },
    )


__all__ = ["router"]

"""Campaigns API Routes - Combined Router.

Aggregates all campaign-related endpoints.
"""

from fastapi import APIRouter

from backend.api.routes.campaigns.generate import router as generate_router
from backend.api.routes.campaigns.templates import router as templates_router
from backend.api.routes.campaigns.validate import router as validate_router
from backend.api.routes.campaigns.analytics import router as analytics_router

# Combined campaigns router
# Note: No prefix here - main.py includes this router at /api/v1/campaigns
router = APIRouter(tags=["Campaigns"])

# Include sub-routers
router.include_router(generate_router)
router.include_router(templates_router)
router.include_router(validate_router)
router.include_router(analytics_router)

__all__ = ["router"]

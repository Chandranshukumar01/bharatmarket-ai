"""Campaign API routes - refactored from monolithic campaigns.py."""

from __future__ import annotations

from fastapi import APIRouter

from .analytics import router as analytics_router
from .generate import router as generate_router
from .templates import router as templates_router
from .validate import router as validate_router

router = APIRouter()

# Include sub-routers
router.include_router(analytics_router, tags=["campaign-analytics"])
router.include_router(generate_router, tags=["campaign-generation"])
router.include_router(templates_router, tags=["campaign-templates"])
router.include_router(validate_router, tags=["campaign-validation"])

__all__ = ["router"]

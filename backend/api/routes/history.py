from __future__ import annotations

from typing import Optional

from fastapi import APIRouter

from backend.services.persistence import list_campaign_runs, list_prediction_runs

router = APIRouter()


@router.get("/campaigns")
async def campaign_history(
    limit: int = 50,
    offset: int = 0,
    city: Optional[str] = None,
    business_type: Optional[str] = None,
):
    return {
        "items": await list_campaign_runs(
            limit=limit,
            offset=offset,
            city=city.lower() if city else None,
            business_type=business_type.lower() if business_type else None,
        ),
        "limit": limit,
        "offset": offset,
    }


@router.get("/predictions")
async def prediction_history(
    limit: int = 50,
    offset: int = 0,
    city: Optional[str] = None,
    business_type: Optional[str] = None,
):
    return {
        "items": await list_prediction_runs(
            limit=limit,
            offset=offset,
            city=city.lower() if city else None,
            business_type=business_type.lower() if business_type else None,
        ),
        "limit": limit,
        "offset": offset,
    }

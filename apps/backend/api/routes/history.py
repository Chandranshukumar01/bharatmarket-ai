from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query

from backend.api.dependencies import get_current_business, get_current_user
from backend.core.persistence.service import list_campaign_runs, list_prediction_runs

router = APIRouter()


@router.get("/campaigns")
async def campaign_history(
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    city: Optional[str] = None,
    business_type: Optional[str] = None,
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    return {
        "items": await list_campaign_runs(
            limit=limit,
            offset=offset,
            city=city.lower() if city else None,
            business_type=business_type.lower() if business_type else None,
            business_id=business_id,
        ),
        "limit": limit,
        "offset": offset,
    }


@router.get("/predictions")
async def prediction_history(
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    city: Optional[str] = None,
    business_type: Optional[str] = None,
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    return {
        "items": await list_prediction_runs(
            limit=limit,
            offset=offset,
            city=city.lower() if city else None,
            business_type=business_type.lower() if business_type else None,
            business_id=business_id,
        ),
        "limit": limit,
        "offset": offset,
    }

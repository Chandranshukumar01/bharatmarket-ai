"""Decision Intelligence API Routes
Transforming predictions into governed business decisions.
"""

import logging
import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.api.dependencies import get_current_user, get_current_business

router = APIRouter()
logger = logging.getLogger(__name__)

class InventoryDecisionRequest(BaseModel):
    city: str
    festival: str
    business_type: str
    historical_avg_daily_sales: float

@router.post("/decision/shop-owner/inventory")
async def get_inventory_decision(
    request: InventoryDecisionRequest,
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    """
    Get a concrete inventory decision for a shop owner (Phase 8).
    Combines prediction, insight, and risk assessment into a single recommendation.
    """
    from backend.domain.prediction.workflow import get_shop_owner_workflow
    
    try:
        workflow = get_shop_owner_workflow()
        return await workflow.execute(
            city=request.city,
            festival=request.festival,
            business_type=request.business_type,
            historical_avg_daily_sales=request.historical_avg_daily_sales
        )
    except Exception as e:
        logger.exception("Inventory decision workflow failed")
        raise HTTPException(status_code=500, detail="Decision engine failure")


class OutcomeRequest(BaseModel):
    sales_delta: float
    stockout_rate: float
    leftover_inventory: float

@router.post("/decision/outcome/{decision_id}")
async def record_decision_outcome(
    decision_id: int,
    request: OutcomeRequest,
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    """
    Record the real-world outcome of a governed decision (Phase 9).
    Classifies result as Success, Failure, or Neutral based on metrics.
    """
    from backend.domain.prediction.outcome import get_outcome_store
    
    store = get_outcome_store()
    outcome = store.record_outcome(decision_id, request.dict())
    return outcome

@router.get("/decision/outcome/{decision_id}")
async def get_decision_outcome(
    decision_id: int,
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    """
    Retrieve the evaluated outcome for a specific decision.
    """
    from backend.domain.prediction.outcome import get_outcome_store
    
    store = get_outcome_store()
    outcome = store.get_outcome(decision_id)
    if not outcome:
        raise HTTPException(status_code=404, detail="Outcome not found")
    return outcome

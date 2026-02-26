"""Budget Management API Routes."""

from fastapi import APIRouter, Depends
from typing import List, Dict, Any

from backend.services.budget_manager import BudgetManager, get_budget_manager

router = APIRouter(prefix="/budget", tags=["Budget Management"])


@router.get("/status", response_model=List[Dict[str, Any]])
async def get_budget_status(manager: BudgetManager = Depends(get_budget_manager)):
    """Get current usage status of free tier resources."""
    return manager.get_status()

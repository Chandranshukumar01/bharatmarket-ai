"""Revenue Attribution API Routes."""

from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException

from backend.domain.analytics.attribution import (
    AttributionService,
    get_attribution_service,
)

router = APIRouter(prefix="/attribution", tags=["Revenue Attribution"])


@router.get("/customer/{customer_id}")
async def get_customer_attribution(
    customer_id: str,
    model: str = "linear",
    service: AttributionService = Depends(get_attribution_service),
):
    """Get revenue attribution breakdown for a specific customer journey."""
    journey = await service.get_customer_journey(customer_id)
    if not journey:
        raise HTTPException(status_code=404, detail="Customer journey not found")

    attribution = await service.calculate_attribution(customer_id, model=model)
    return {
        "customer_id": customer_id,
        "journey": journey,
        "model_used": model,
        "attribution_breakdown": attribution,
    }


@router.get("/campaign/{campaign_id}/impact")
async def get_campaign_impact(
    campaign_id: str, service: AttributionService = Depends(get_attribution_service)
):
    """Get the total attributed revenue impact for a campaign across all models."""
    return await service.get_campaign_revenue_impact(campaign_id)


@router.get("/customer/{customer_id}/sankey")
async def get_journey_sankey(
    customer_id: str, service: AttributionService = Depends(get_attribution_service)
):
    """Get data formatted for a Sankey diagram visualization of the customer journey."""
    journey = await service.get_customer_journey(customer_id)
    if not journey:
        raise HTTPException(status_code=404, detail="Customer journey not found")

    nodes: List[Dict[str, Any]] = []
    links: List[Dict[str, Any]] = []

    # Process touchpoints
    for i, t in enumerate(journey["touchpoints"]):
        node_name = f"Campaign: {t['name']}"
        if node_name not in [n["name"] for n in nodes]:
            nodes.append({"name": node_name})

        # Link to next touchpoint or first purchase
        if i < len(journey["touchpoints"]) - 1:
            next_t = journey["touchpoints"][i + 1]
            links.append(
                {
                    "source": node_name,
                    "target": f"Campaign: {next_t['name']}",
                    "value": 1,
                }
            )
        elif journey["purchases"]:
            links.append({"source": node_name, "target": "Purchases", "value": 1})

    if journey["purchases"]:
        nodes.append({"name": "Purchases"})
        for p in journey["purchases"]:
            node_name = f"Product: {p['product']}"
            if node_name not in [n["name"] for n in nodes]:
                nodes.append({"name": node_name})
            links.append(
                {"source": "Purchases", "target": node_name, "value": p["amount"]}
            )

    return {"nodes": nodes, "links": links}

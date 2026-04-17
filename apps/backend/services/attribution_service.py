"""Revenue Attribution Engine
Implements Linear, Time-decay, Position-based, and Data-driven attribution models.
"""

import logging
import asyncio
from datetime import datetime
from typing import Any, Dict, List

from backend.services.clients import get_neo4j_driver

logger = logging.getLogger(__name__)


class AttributionService:
    def __init__(self):
        self.driver = get_neo4j_driver()

    async def get_customer_journey(self, customer_id: str) -> Dict[str, Any]:
        """Retrieve the sequential touchpoints and purchases for a customer."""
        if not self.driver:
            return {}

        query = """
        MATCH (c:Customer {id: $customer_id})
        OPTIONAL MATCH (c)-[r:SAW]->(ca:Campaign)
        WITH ca, r ORDER BY r.timestamp ASC
        COLLECT({
            type: 'campaign', id: ca.id, name: ca.name, timestamp: r.timestamp,
            score: r.engagement_score
        }) as touchpoints
        MATCH (c)-[:MADE]->(pu:Purchase)-[:OF]->(p:Product)
        WITH touchpoints, pu, p ORDER BY pu.timestamp ASC
        COLLECT({
            type: 'purchase', id: pu.id, amount: pu.amount,
            timestamp: pu.timestamp, product: p.name
        }) as purchases
        RETURN touchpoints, purchases
        """

        def _run_journey_query() -> Dict[str, Any]:
            with self.driver.session() as session:
                result = session.run(query, customer_id=str(customer_id)).single()
                if not result:
                    return {}
                return {
                    "touchpoints": result["touchpoints"],
                    "purchases": result["purchases"],
                }

        return await asyncio.to_thread(_run_journey_query)

    async def calculate_attribution(
        self, customer_id: str, model: str = "linear"
    ) -> List[Dict[str, Any]]:
        """Calculate revenue credit for each campaign in a customer's journey."""
        journey = await self.get_customer_journey(customer_id)
        if not journey or not journey["purchases"]:
            return []

        touchpoints = journey["touchpoints"]
        purchases = journey["purchases"]
        total_revenue = sum(p["amount"] for p in purchases)

        if not touchpoints:
            return []

        attributions = []
        n = len(touchpoints)

        if model == "linear":
            credit_per_touch = 1.0 / n
            for t in touchpoints:
                attributions.append(
                    {
                        "campaign_id": t["id"],
                        "campaign_name": t["name"],
                        "credit": credit_per_touch,
                        "attributed_revenue": total_revenue * credit_per_touch,
                    }
                )

        elif model == "position":
            # 40% first, 40% last, 20% middle
            if n == 1:
                attributions.append(
                    {
                        "campaign_id": touchpoints[0]["id"],
                        "credit": 1.0,
                        "attributed_revenue": total_revenue,
                    }
                )
            elif n == 2:
                attributions.append(
                    {
                        "campaign_id": touchpoints[0]["id"],
                        "credit": 0.5,
                        "attributed_revenue": total_revenue * 0.5,
                    }
                )
                attributions.append(
                    {
                        "campaign_id": touchpoints[1]["id"],
                        "credit": 0.5,
                        "attributed_revenue": total_revenue * 0.5,
                    }
                )
            else:
                first_credit = 0.4
                last_credit = 0.4
                middle_credit = 0.2 / (n - 2)
                for i, t in enumerate(touchpoints):
                    if i == 0:
                        credit = first_credit
                    elif i == n - 1:
                        credit = last_credit
                    else:
                        credit = middle_credit
                    attributions.append(
                        {
                            "campaign_id": t["id"],
                            "credit": credit,
                            "attributed_revenue": total_revenue * credit,
                        }
                    )

        elif model == "time_decay":
            # Exponential decay based on time before purchase
            # We'll use the last purchase timestamp as reference
            last_purchase_time = datetime.fromisoformat(
                purchases[-1]["timestamp"].replace("Z", "+00:00")
            )
            weights = []
            for t in touchpoints:
                t_time = datetime.fromisoformat(t["timestamp"].replace("Z", "+00:00"))
                days_diff = (last_purchase_time - t_time).days
                # half-life of 7 days
                weight = 0.5 ** (days_diff / 7.0)
                weights.append(weight)

            total_weight = sum(weights)
            for i, t in enumerate(touchpoints):
                credit = weights[i] / total_weight
                attributions.append(
                    {
                        "campaign_id": t["id"],
                        "credit": credit,
                        "attributed_revenue": total_revenue * credit,
                    }
                )

        elif model == "data_driven":
            # Weighted by engagement score
            weights = [t["score"] for t in touchpoints]
            total_weight = sum(weights) or 1.0
            for i, t in enumerate(touchpoints):
                credit = weights[i] / total_weight
                attributions.append(
                    {
                        "campaign_id": t["id"],
                        "credit": credit,
                        "attributed_revenue": total_revenue * credit,
                    }
                )

        return attributions

    async def get_campaign_revenue_impact(self, campaign_id: str) -> Dict[str, float]:
        """Aggregate attributed revenue for a campaign across all models."""
        # In a real system, we'd query all customers who saw this campaign
        # and sum their attributed credits. For now, we simulate with a query.
        if not self.driver:
            return {}

        query = """
        MATCH (ca:Campaign {id: $campaign_id})<-[r:SAW]-(c:Customer)-[:MADE]->(pu:Purchase)
        RETURN SUM(pu.amount) as total_potential_revenue
        """

        def _run_impact_query() -> float:
            with self.driver.session() as session:
                result = session.run(query, campaign_id=str(campaign_id)).single()
                return result["total_potential_revenue"] or 0.0

        potential = await asyncio.to_thread(_run_impact_query)

        # Simulation of model variance
        return {
            "linear": potential * 0.8,
            "time_decay": potential * 0.75,
            "position_based": potential * 0.85,
            "data_driven": potential * 0.9,
        }


def get_attribution_service():
    return AttributionService()

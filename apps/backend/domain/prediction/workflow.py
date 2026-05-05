from typing import Any

from backend.domain.prediction.audit import get_audit_store
from backend.domain.prediction.insights import get_insight_engine
from backend.domain.prediction.orchestrator import orchestrate_festival_prediction


class ShopOwnerInventoryWorkflow:
    """
    Decision Intelligence Workflow for Retail Shop Owners (Phase 8).
    Translates complex AI predictions into concrete inventory decisions.
    """

    async def execute(
        self, city: str, festival: str, business_type: str, historical_avg_daily_sales: float
    ) -> dict[str, Any]:
        """
        Execute the end-to-end inventory decision workflow.
        """
        # 1. Run the Core Prediction (Truth Generation)
        result = await orchestrate_festival_prediction(
            city=city,
            festival=festival,
            business_type=business_type,
            historical_avg_daily_sales=historical_avg_daily_sales,
        )

        # 2. Get the Audit Log Index for this run
        store = get_audit_store()
        log_index = len(store.get_logs()) - 1

        # 3. Extract Insights (Actionable Logic)
        engine = get_insight_engine()
        insights = engine.generate_insight(log_index)

        # 4. Synthesize into a Concrete Decision
        predicted_sales = result.get("prediction", {}).get(
            "predicted_sales", historical_avg_daily_sales
        )
        inventory_delta = predicted_sales - historical_avg_daily_sales

        confidence = result.get("confidence", 0)
        risk_level = "LOW" if confidence > 0.85 else "MEDIUM" if confidence > 0.7 else "HIGH"

        return {
            "workflow_id": "SHOP_OWNER_INVENTORY_v1",
            "decision": {
                "summary": f"Increase stock by {inventory_delta:.0f} units for {festival}.",
                "recommended_action": "PLACE_PURCHASE_ORDER"
                if inventory_delta > 0
                else "MAINTAIN_STOCK",
                "target_inventory_level": predicted_sales,
                "risk_level": risk_level,
            },
            "evidence": {
                "prediction": predicted_sales,
                "confidence": confidence,
                "primary_driver": insights["insights"]["recommendations"][0]["message"]
                if insights["insights"]["recommendations"]
                else "Market Trend",
                "opportunity": insights["insights"]["opportunities"][0]["message"]
                if insights["insights"]["opportunities"]
                else "None detected",
            },
        }


# Singleton
_workflow = ShopOwnerInventoryWorkflow()


def get_shop_owner_workflow() -> ShopOwnerInventoryWorkflow:
    return _workflow

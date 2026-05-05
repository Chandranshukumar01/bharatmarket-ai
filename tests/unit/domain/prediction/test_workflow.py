import pytest
from apps.backend.domain.prediction.workflow import ShopOwnerInventoryWorkflow
from apps.backend.domain.prediction.audit import get_audit_store

pytestmark = pytest.mark.unit

class TestShopOwnerInventoryWorkflow:
    """
    Validates the Retail Shop Owner Decision Workflow (Phase 8).
    Ensures predictions are correctly transformed into actionable stock decisions.
    """

    def setup_method(self):
        self.workflow = ShopOwnerInventoryWorkflow()
        get_audit_store().clear()

    @pytest.mark.asyncio
    async def test_inventory_increase_decision(self):
        """
        BEHAVIOR_ID: WORKFLOW_001
        BEHAVIOR: Suggest a stock increase when predicted sales exceed historical average.
        """
        # Note: We are calling the actual orchestrator here.
        # Since it's deterministic in its fallback logic, we can assert on the decision structure.
        report = await self.workflow.execute(
            city="jaipur",
            festival="diwali",
            business_type="retail",
            historical_avg_daily_sales=1000.0
        )
        
        # Decision Assertions
        assert report["workflow_id"] == "SHOP_OWNER_INVENTORY_v1"
        assert "decision" in report
        assert "recommended_action" in report["decision"]
        
        # Evidence Assertions
        assert "prediction" in report["evidence"]
        assert "confidence" in report["evidence"]
        
        # Business Logic Assertion
        if report["evidence"]["prediction"] > 1000.0:
            assert report["decision"]["recommended_action"] == "PLACE_PURCHASE_ORDER"
            assert "Increase stock" in report["decision"]["summary"]
        else:
            assert report["decision"]["recommended_action"] == "MAINTAIN_STOCK"

    @pytest.mark.asyncio
    async def test_workflow_generates_audit_log(self):
        """
        BEHAVIOR_ID: WORKFLOW_002
        BEHAVIOR: Workflow execution must result in a new truth entry in the audit store.
        """
        store = get_audit_store()
        assert len(store.get_logs()) == 0
        
        await self.workflow.execute(
            city="lucknow",
            festival="holi",
            business_type="retail",
            historical_avg_daily_sales=500.0
        )
        
        assert len(store.get_logs()) == 1

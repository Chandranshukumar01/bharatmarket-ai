import pytest
from apps.backend.domain.prediction.outcome import OutcomeStore, OutcomeStatus
from apps.backend.domain.prediction.insights import PredictionInsightEngine
from apps.backend.domain.prediction.audit import get_audit_store

pytestmark = pytest.mark.unit

class TestOutcomeIntelligence:
    """
    Validates the Outcome Tracking & Feedback System (Phase 9).
    Ensures the loop between Decision -> Outcome -> Feedback is closed.
    """

    def setup_method(self):
        self.store = OutcomeStore()
        self.insight_engine = PredictionInsightEngine()
        get_audit_store().clear()

    def test_record_success_outcome(self):
        """
        BEHAVIOR_ID: OUTCOME_001
        BEHAVIOR: Classify outcome as SUCCESS when sales increase and stockouts are low.
        """
        metrics = {
            "sales_delta": 0.25,      # 25% increase
            "stockout_rate": 0.02,    # 2% stockout (Good)
            "leftover_inventory": 0.05 # 5% waste (Good)
        }
        outcome = self.store.record_outcome(decision_id=1, metrics=metrics)
        
        assert outcome["evaluation"]["status"] == OutcomeStatus.SUCCESS
        assert outcome["evaluation"]["score"] > 0

    def test_record_failure_outcome(self):
        """
        BEHAVIOR_ID: OUTCOME_002
        BEHAVIOR: Classify outcome as FAILURE when stockout rate is high.
        """
        metrics = {
            "sales_delta": 0.05,
            "stockout_rate": 0.30,     # 30% stockout (Bad)
            "leftover_inventory": 0.01
        }
        outcome = self.store.record_outcome(decision_id=2, metrics=metrics)
        
        assert outcome["evaluation"]["status"] == OutcomeStatus.FAILURE

    def test_insight_feedback_loop(self):
        """
        BEHAVIOR_ID: OUTCOME_003
        BEHAVIOR: Insight engine must detect past outcomes and include them in insights.
        """
        # 1. Setup Audit
        audit = get_audit_store()
        audit.record_prediction(inputs={"city": "mumbai", "festival": "diwali"}, result={}, explanation={})
        
        # 2. Setup Outcome (Pre-fill singleton used by get_insight_engine)
        from apps.backend.domain.prediction.outcome import get_outcome_store
        outcome_store = get_outcome_store()
        outcome_store.record_outcome(decision_id=0, metrics={"sales_delta": 0.2})
        
        # 3. Action: Generate Insight for index 0
        insight_pack = self.insight_engine.generate_insight(0)
        
        # 4. Assertions
        feedback = insight_pack["insights"]["feedback"]
        assert len(feedback) == 1
        assert "HISTORICAL_PERFORMANCE" in feedback[0]["type"]
        assert feedback[0]["status"] == OutcomeStatus.SUCCESS

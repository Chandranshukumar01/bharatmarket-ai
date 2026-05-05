import pytest
from apps.backend.domain.prediction.insights import PredictionInsightEngine
from apps.backend.domain.prediction.audit import get_audit_store, get_drift_ledger

pytestmark = pytest.mark.unit

class TestPredictionInsightEngine:
    """
    Validates the Prediction Insight Engine (Phase 8).
    Tests the transformation of truth data into actionable business intelligence.
    """

    def setup_method(self):
        self.engine = PredictionInsightEngine()
        self.audit_store = get_audit_store()
        self.drift_ledger = get_drift_ledger()
        self.audit_store.clear()
        self.drift_ledger._entries = []

    def test_low_confidence_risk_signal(self):
        """
        BEHAVIOR_ID: INSIGHT_001
        BEHAVIOR: Generate a Risk Signal when prediction confidence is low.
        """
        # Setup: Record low confidence prediction (0.6)
        self.audit_store.record_prediction(
            inputs={"city": "delhi", "festival": "holi"},
            result={"prediction": {"predicted_sales": 1000}, "confidence": 0.6},
            explanation={}
        )
        
        # Action
        insight_pack = self.engine.generate_insight(0)
        
        # Assertions
        risks = insight_pack["insights"]["risk_signals"]
        assert len(risks) == 1
        assert risks[0]["type"] == "LOW_CONFIDENCE_WARNING"
        assert insight_pack["summary"] == "CAUTION_REQUIRED"

    def test_market_uptrend_opportunity_signal(self):
        """
        BEHAVIOR_ID: INSIGHT_002
        BEHAVIOR: Generate an Opportunity Signal when upward drift evolution is detected.
        """
        # 1. Setup Audit
        self.audit_store.record_prediction(
            inputs={"city": "mumbai", "festival": "diwali"},
            result={"prediction": {"predicted_sales": 1500}},
            explanation={}
        )
        
        # 2. Setup Drift (Evolved from 1.5x -> 1.6x)
        self.drift_ledger.record_decision(
            log_index=0,
            classification="ACCEPTED_EVOLUTION",
            reason="Market growth",
            before_state=1.5,
            after_state=1.6
        )
        
        # Action
        insight_pack = self.engine.generate_insight(0)
        
        # Assertions
        opps = insight_pack["insights"]["opportunities"]
        assert len(opps) == 1
        assert opps[0]["type"] == "MARKET_UPTREND_DETECTED"
        assert opps[0]["action"] == "SCALE_UP"
        assert insight_pack["summary"] == "HIGH_GROWTH_OPPORTUNITY"

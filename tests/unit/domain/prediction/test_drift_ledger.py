import pytest
from apps.backend.domain.prediction.audit import DriftLedger

pytestmark = pytest.mark.unit

class TestDriftLedger:
    """
    Validates the Drift Ledger governance component (Phase 7.1).
    Fully state-based, mock-free tests.
    """

    def setup_method(self):
        self.ledger = DriftLedger()

    def test_record_accepted_evolution(self):
        """
        BEHAVIOR_ID: GOV_DRIFT_001
        BEHAVIOR: Successfully record an intentional business logic evolution.
        """
        decision = self.ledger.record_decision(
            log_index=5,
            classification="ACCEPTED_EVOLUTION",
            reason="Market multiplier upgraded from 1.5x to 1.6x for Mumbai/Diwali corridor.",
            before_state=1500.0,
            after_state=1600.0
        )
        
        # State Assertions
        assert len(self.ledger.get_decisions()) == 1
        assert decision["classification"] == "ACCEPTED_EVOLUTION"
        assert decision["delta"]["before"] == 1500.0
        assert decision["delta"]["after"] == 1600.0
        assert "timestamp" in decision

    def test_record_regression_decision(self):
        """
        BEHAVIOR_ID: GOV_DRIFT_002
        BEHAVIOR: Successfully record a regression decision to trigger rollback logic.
        """
        self.ledger.record_decision(
            log_index=10,
            classification="REGRESSION",
            reason="Cache hit failed to trigger for exact match; logic error in semantic lookup.",
            before_state="CACHE_HIT",
            after_state="COMPUTE_MISS"
        )
        
        assert self.ledger.get_decisions()[0]["classification"] == "REGRESSION"

import pytest

from apps.backend.domain.prediction.audit import PredictionAuditLog

pytestmark = pytest.mark.unit


class TestPredictionAuditLog:
    """
    Validates the Prediction Audit Log Stream feature (Phase 7).
    Fully state-based, mock-free tests.
    """

    def setup_method(self):
        """Reset the log before each test."""
        self.audit_log = PredictionAuditLog()

    def test_records_computed_prediction_accurately(self):
        """
        BEHAVIOR_ID: ORCH_AUDIT_001
        BEHAVIOR: Accurately records a standard computed prediction to the audit stream.
        """
        inputs = {
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "retail",
            "historical_avg_daily_sales": 1000.0,
        }
        result = {
            "prediction": {"predicted_sales": 1500.0},
            "confidence": 0.85,
            "cached_fallback": False,
        }
        explanation = {
            "primary_driver": "Festival Multiplier (Diwali)",
            "data_lineage": "Computed via PredictionService",
        }

        # Action
        recorded_entry = self.audit_log.record_prediction(inputs, result, explanation)

        # State Assertions
        assert len(self.audit_log.get_logs()) == 1

        # Verify recorded entry matches the output state
        assert recorded_entry["inputs"] == inputs
        assert recorded_entry["cache_hit"] is False
        assert recorded_entry["final_prediction"] == 1500.0
        assert recorded_entry["confidence"] == 0.85
        assert recorded_entry["primary_driver"] == "Festival Multiplier (Diwali)"
        assert recorded_entry["data_lineage"] == "Computed via PredictionService"
        assert "timestamp" in recorded_entry

    def test_records_cached_prediction_accurately(self):
        """
        BEHAVIOR_ID: ORCH_AUDIT_002
        BEHAVIOR: Accurately records a cached fallback prediction.
        """
        inputs = {
            "city": "delhi",
            "festival": "holi",
            "business_type": "electronics",
            "historical_avg_daily_sales": 500.0,
        }
        result = {
            "prediction": {"predicted_sales": 600.0},
            "confidence": 0.60,
            "cached_fallback": True,
        }
        explanation = {
            "primary_driver": "Historical Cached Pattern",
            "data_lineage": "Retrieved from SemanticCache",
        }

        # Action
        self.audit_log.record_prediction(inputs, result, explanation)

        # State Assertions
        logs = self.audit_log.get_logs()
        assert len(logs) == 1
        assert logs[0]["cache_hit"] is True
        assert logs[0]["final_prediction"] == 600.0
        assert logs[0]["primary_driver"] == "Historical Cached Pattern"

    def test_clear_audit_logs(self):
        """
        BEHAVIOR_ID: ORCH_AUDIT_003
        BEHAVIOR: Successfully clears audit logs to maintain state isolation.
        """
        inputs = {"city": "mumbai", "festival": "diwali"}
        self.audit_log.record_prediction(inputs, {}, {})

        assert len(self.audit_log.get_logs()) == 1

        self.audit_log.clear()
        assert len(self.audit_log.get_logs()) == 0

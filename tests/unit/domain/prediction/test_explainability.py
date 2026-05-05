import pytest
from apps.backend.domain.prediction.explainability import generate_prediction_explanation

pytestmark = pytest.mark.unit

class TestPredictionExplainability:
    """
    Validates the Explainability Layer which translates raw prediction states
    into human-readable reasoning traces. NO MOCKS ALLOWED.
    """
    
    def test_explains_computed_high_confidence_prediction(self):
        """
        BEHAVIOR_ID: ORCH_EXPL_001
        BEHAVIOR: Correctly traces a standard computed prediction with high confidence.
        """
        prediction_state = {
            "prediction": {"expected_uplift_percent": 45.0, "predicted_sales": 1450.0},
            "confidence": 0.85,
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "retail"
        }
        
        explanation = generate_prediction_explanation(prediction_state)
        
        # Outcome Assertions
        assert explanation["data_lineage"] == "Computed via PredictionService"
        assert explanation["primary_driver"] == "Festival Multiplier (Diwali)"
        assert "High confidence" in explanation["confidence_assessment"]
        assert any("Positive uplift of 45.0%" in mod for mod in explanation["modifiers"])

    def test_explains_cached_fallback_prediction(self):
        """
        BEHAVIOR_ID: ORCH_EXPL_002
        BEHAVIOR: Identifies cache lineage and warns about fallback context.
        """
        prediction_state = {
            "prediction": {"expected_uplift_percent": 20.0, "predicted_sales": 1200.0},
            "confidence": 0.60,
            "city": "delhi",
            "festival": "holi",
            "cached_fallback": True,
            "stale_warning": "Using cached prediction due to service timeout"
        }
        
        explanation = generate_prediction_explanation(prediction_state)
        
        assert explanation["data_lineage"] == "Retrieved from SemanticCache"
        assert explanation["primary_driver"] == "Historical Cached Pattern"
        assert "Medium confidence" in explanation["confidence_assessment"]
        assert any("Using cached prediction" in mod for mod in explanation["modifiers"])

    def test_explains_guardrail_adjusted_prediction(self):
        """
        BEHAVIOR_ID: ORCH_EXPL_003
        BEHAVIOR: Shifts primary driver if guardrails modified the raw output.
        """
        prediction_state = {
            "prediction": {"expected_uplift_percent": 150.0, "predicted_sales": 2500.0},
            "confidence": 0.30,
            "city": "pune",
            "festival": "ganesh_chaturthi",
            "guardrail_adjustments": ["Capped maximum uplift to 150% due to historical variance bounds"]
        }
        
        explanation = generate_prediction_explanation(prediction_state)
        
        assert explanation["primary_driver"] == "Guardrail Modified Prediction"
        assert "Low confidence" in explanation["confidence_assessment"]
        assert any("Capped maximum uplift" in mod for mod in explanation["modifiers"])

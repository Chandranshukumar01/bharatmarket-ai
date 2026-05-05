from typing import Dict, Any

def generate_prediction_explanation(prediction_result: Dict[str, Any]) -> Dict[str, Any]:
    """
    Generates a human-readable and structured reasoning trace for a given prediction.
    Acts as the Explainability Layer to provide transparency into how a prediction was formed.
    """
    explanation = {
        "primary_driver": "",
        "confidence_assessment": "",
        "data_lineage": "",
        "modifiers": []
    }
    
    # 1. Evaluate Data Lineage and Primary Driver
    if prediction_result.get("cached_fallback"):
        explanation["data_lineage"] = "Retrieved from SemanticCache"
        explanation["primary_driver"] = "Historical Cached Pattern"
        explanation["modifiers"].append("Using cached prediction due to service timeout or cache hit.")
    else:
        explanation["data_lineage"] = "Computed via PredictionService"
        festival = prediction_result.get("festival", "Unknown")
        explanation["primary_driver"] = f"Festival Multiplier ({festival.title()})"
        
    # 2. Evaluate Confidence Assessment
    confidence = prediction_result.get("confidence", 0.0)
    if confidence >= 0.8:
        explanation["confidence_assessment"] = "High confidence based on strong historical signals."
    elif confidence >= 0.5:
        explanation["confidence_assessment"] = "Medium confidence; variance expected."
    else:
        explanation["confidence_assessment"] = "Low confidence; highly speculative."
        
    # 3. Evaluate Modifiers (Uplift)
    pred_data = prediction_result.get("prediction", {})
    uplift = pred_data.get("expected_uplift_percent", 0.0)
    
    if uplift > 0:
        explanation["modifiers"].append(f"Positive uplift of {uplift:.1f}% applied due to festival demand.")
    elif uplift < 0:
        explanation["modifiers"].append(f"Negative adjustment of {uplift:.1f}% applied.")
        
    # 4. Check for Guardrail Adjustments
    guardrail_adj = prediction_result.get("guardrail_adjustments", [])
    if guardrail_adj:
        explanation["primary_driver"] = "Guardrail Modified Prediction"
        for adj in guardrail_adj:
            explanation["modifiers"].append(f"Guardrail Applied: {adj}")
            
    return explanation

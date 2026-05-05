from typing import Dict, Any, Optional
from backend.domain.prediction.orchestrator import orchestrate_festival_prediction
from backend.domain.prediction.audit import get_audit_store

class PredictionSimulator:
    """
    Simulation engine to replay and debug past predictions.
    Used for regression testing, drift detection, and observability (Phase 7).
    """
    
    def __init__(self, orchestration_fn=None):
        self.orchestration_fn = orchestration_fn or orchestrate_festival_prediction
    
    async def replay_prediction(self, log_index: int, orchestration_fn=None) -> Dict[str, Any]:
        """
        Replay a prediction from the audit log and compare with the historical result.
        """
        orch_fn = orchestration_fn or self.orchestration_fn
        logs = get_audit_store().get_logs()
        if log_index < 0 or log_index >= len(logs):
            raise ValueError(f"Invalid audit log index: {log_index}")
            
        historical_entry = logs[log_index]
        inputs = historical_entry["inputs"]
        
        # 1. Re-execute the orchestration under current system state
        current_result = await orch_fn(
            city=inputs["city"],
            festival=inputs["festival"],
            business_type=inputs["business_type"],
            historical_avg_daily_sales=inputs["historical_avg_daily_sales"]
        )
        
        # 2. Compute drift (observable behavioral delta)
        historical_val = historical_entry.get("final_prediction")
        current_val = current_result.get("prediction", {}).get("predicted_sales") if isinstance(current_result.get("prediction"), dict) else None
        
        drift_detected = False
        drift_magnitude = 0.0
        
        if historical_val is not None and current_val is not None:
            drift_magnitude = abs(current_val - historical_val)
            # Define drift threshold (e.g., 0.01 for floating point noise)
            if drift_magnitude > 0.01:
                drift_detected = True
                
        return {
            "replayed_at": historical_entry["timestamp"],
            "inputs": inputs,
            "historical_result": {
                "prediction": historical_val,
                "confidence": historical_entry.get("confidence"),
                "driver": historical_entry.get("primary_driver")
            },
            "current_result": {
                "prediction": current_val,
                "confidence": current_result.get("confidence"),
                "explanation": current_result.get("explanation")
            },
            "drift": {
                "detected": drift_detected,
                "magnitude": drift_magnitude,
                "status": "BEHAVIOR_DRIFTED" if drift_detected else "DETERMINISTIC_STABLE"
            }
        }

# Singleton simulator
_simulator = PredictionSimulator()

def get_prediction_simulator() -> PredictionSimulator:
    return _simulator

from typing import Dict, Any, List, Optional
from datetime import datetime, UTC
from enum import Enum

class OutcomeStatus(str, Enum):
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"
    NEUTRAL = "NEUTRAL"
    PENDING = "PENDING"

class CalibrationResponse(str, Enum):
    ACCEPT = "ACCEPT"
    OVERRIDE = "OVERRIDE"
    CONFUSED = "CONFUSED"

class ConfusionReason(str, Enum):
    TOO_COMPLEX = "TOO_COMPLEX"
    IRRELEVANT = "IRRELEVANT"
    UNCLEAR_LOGIC = "UNCLEAR_LOGIC"
    MISSING_CONTEXT = "MISSING_CONTEXT"
    NONE = "NONE"

class OutcomeStore:
    """
    Persistence layer for Decision Outcomes (Phase 9).
    Tracks whether recommendations led to successful business results.
    """
    def __init__(self):
        self._outcomes: Dict[int, Dict[str, Any]] = {}

    def record_outcome(self, decision_id: int, metrics: Dict[str, float]) -> Dict[str, Any]:
        """
        Record and evaluate the outcome of a business decision.
        """
        sales_delta = metrics.get("sales_delta", 0.0)
        stockout_rate = metrics.get("stockout_rate", 0.0)
        leftover_inv = metrics.get("leftover_inventory", 0.0)
        
        # Simple Evaluation Logic (Deterministic Phase 9 Rules)
        status = OutcomeStatus.NEUTRAL
        if sales_delta > 0.1 and stockout_rate < 0.05:
            status = OutcomeStatus.SUCCESS
        elif stockout_rate > 0.2 or leftover_inv > 0.3:
            status = OutcomeStatus.FAILURE
            
        outcome = {
            "decision_id": decision_id,
            "timestamp": datetime.now(UTC).isoformat(),
            "metrics": metrics,
            "evaluation": {
                "status": status,
                "score": self._calculate_score(metrics)
            }
        }
        self._outcomes[decision_id] = outcome
        return outcome

    def record_calibration_event(
        self,
        recommendation_id: str,
        context: Dict[str, str],
        output_decision: Dict[str, Any],
        response_type: CalibrationResponse,
        override_data: Optional[Dict[str, Any]] = None,
        confusion_reason: ConfusionReason = ConfusionReason.NONE
    ) -> Dict[str, Any]:
        """
        Phase 1 Instrumentation: Capture raw human response without interpretation.
        """
        event = {
            "recommendation_id": recommendation_id,
            "context": context,
            "output_decision": output_decision,
            "response": {
                "type": response_type,
                "override_data": override_data,
                "confusion_reason": confusion_reason
            },
            "timestamp": datetime.now(UTC).isoformat()
        }
        # In-memory store for Phase 1 (Maintenance mode)
        if not hasattr(self, "_calibration_events"):
            self._calibration_events = []
        self._calibration_events.append(event)
        return event

    def get_calibration_events(self) -> List[Dict[str, Any]]:
        return getattr(self, "_calibration_events", [])

    def get_outcome(self, decision_id: int) -> Optional[Dict[str, Any]]:
        return self._outcomes.get(decision_id)

    def get_all_outcomes(self) -> Dict[int, Dict[str, Any]]:
        return self._outcomes

    def _calculate_score(self, metrics: Dict[str, float]) -> float:
        # Weighted score for outcome quality
        return (metrics.get("sales_delta", 0) * 0.7) - (metrics.get("stockout_rate", 0) * 0.3)

# Singleton
_outcome_store = OutcomeStore()

def get_outcome_store() -> OutcomeStore:
    return _outcome_store

from typing import Dict, Any

class OutcomeStore:
    """
    Primitive 2: Record what actually happened.
    No interpretation. Just facts.
    """
    def __init__(self):
        self._history = {}

    def record(self, decision_id: str, actual_sales: float):
        self._history[decision_id] = actual_sales
        return {"id": decision_id, "actual": actual_sales}

    def get_actual(self, decision_id: str) -> float:
        return self._history.get(decision_id, 0.0)

# Singleton
store = OutcomeStore()

from datetime import UTC, datetime
from typing import Any


class PredictionAuditLog:
    """
    In-memory or structured log model for prediction execution paths.
    Provides system observability by recording the full context of a prediction run.
    """

    def __init__(self):
        self._records: list[dict[str, Any]] = []

    def record_prediction(
        self, inputs: dict[str, Any], result: dict[str, Any], explanation: dict[str, Any]
    ) -> dict[str, Any]:
        """Record a full prediction lifecycle trace."""
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "inputs": inputs,
            "cache_hit": result.get("cached_fallback", False),
            "final_prediction": result.get("prediction", {}).get("predicted_sales")
            if isinstance(result.get("prediction"), dict)
            else None,
            "confidence": result.get("confidence"),
            "primary_driver": explanation.get("primary_driver", "Unknown"),
            "data_lineage": explanation.get("data_lineage", "Unknown"),
        }
        self._records.append(entry)
        return entry

    def get_logs(self) -> list[dict[str, Any]]:
        """Retrieve all audit logs."""
        return self._records

    def clear(self):
        """Clear audit logs (primarily for testing isolation)."""
        self._records.clear()


# Global store for simplicity in MVTC v1.0
# Can be swapped for a database store later if needed.
_audit_store = PredictionAuditLog()


def get_audit_store() -> PredictionAuditLog:
    return _audit_store


class DriftLedger:
    """
    Governance ledger to record behavioral drift decisions.
    Classifies intentional evolution vs unintentional regression.
    """

    def __init__(self):
        self._entries: list[dict[str, Any]] = []

    def record_decision(
        self, log_index: int, classification: str, reason: str, before_state: Any, after_state: Any
    ):
        """Record a formal governance decision on a drift event."""
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "log_index": log_index,
            "classification": classification,  # ACCEPTED_EVOLUTION | REGRESSION | UNCLASSIFIED
            "reason": reason,
            "delta": {"before": before_state, "after": after_state},
        }
        self._entries.append(entry)
        return entry

    def get_decisions(self) -> list[dict[str, Any]]:
        return self._entries

    def get_decision_by_index(self, log_index: int) -> dict[str, Any] | None:
        """Find the latest governance decision for a specific audit log entry."""
        for entry in reversed(self._entries):
            if entry["log_index"] == log_index:
                return entry
        return None


_drift_ledger = DriftLedger()


def get_drift_ledger() -> DriftLedger:
    return _drift_ledger

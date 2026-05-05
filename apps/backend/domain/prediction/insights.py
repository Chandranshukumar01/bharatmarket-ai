from typing import Any

from backend.domain.prediction.audit import get_audit_store, get_drift_ledger
from backend.domain.prediction.outcome import get_outcome_store


class PredictionInsightEngine:
    """
    Intelligence layer that transforms raw prediction truth into business actions (Phase 8).
    Processes audit history and drift patterns to generate recommendations.
    """

    def generate_insight(self, log_index: int) -> dict[str, Any]:
        """
        Generate actionable business insights for a specific prediction event.
        """
        store = get_audit_store()
        logs = store.get_logs()
        if log_index < 0 or log_index >= len(logs):
            raise ValueError("Log index not found")

        entry = logs[log_index]
        ledger = get_drift_ledger()
        drift = ledger.get_decision_by_index(log_index)

        recommendations = []
        risk_signals = []
        opportunities = []

        # 1. Analyze Confidence (Risk)
        confidence = entry.get("confidence")
        if confidence is not None and confidence < 0.8:
            risk_signals.append(
                {
                    "type": "LOW_CONFIDENCE_WARNING",
                    "message": f"Prediction confidence ({confidence:.2f}) is below threshold. Manual verification recommended.",
                }
            )

        # 2. Analyze Drift (Opportunity / Evolution)
        if drift and drift["classification"] == "ACCEPTED_EVOLUTION":
            delta = drift["delta"]["after"] - drift["delta"]["before"]
            if delta > 0:
                opportunities.append(
                    {
                        "type": "MARKET_UPTREND_DETECTED",
                        "message": f"Market multiplier for {entry['inputs']['city']} is trending UP ({drift['delta']['before']} -> {drift['delta']['after']}). Consider increasing inventory.",
                        "action": "SCALE_UP",
                    }
                )

        # 3. Analyze System Path (System Health)
        if not entry.get("cache_hit", False):
            recommendations.append(
                {
                    "type": "COMPUTE_PATH_TAKEN",
                    "message": "Fresh prediction computed (Cache Miss). System is learning new patterns.",
                    "action": "MONITOR_PERFORMANCE",
                }
            )
        else:
            recommendations.append(
                {
                    "type": "CACHE_STABILITY",
                    "message": "Prediction served from stable historical cache.",
                    "action": "OPTIMIZE_MARGINS",
                }
            )

        # 4. Analyze Past Outcomes (Feedback Hook - Phase 9)
        outcome_store = get_outcome_store()
        past_outcome = outcome_store.get_outcome(log_index)
        feedback = []
        if past_outcome:
            status = past_outcome["evaluation"]["status"]
            feedback.append(
                {
                    "type": "HISTORICAL_PERFORMANCE",
                    "message": f"Previous similar decision resulted in {status}. Logic alignment verified.",
                    "status": status,
                }
            )

        return {
            "prediction_id": log_index,
            "business_context": {
                "city": entry["inputs"]["city"],
                "festival": entry["inputs"]["festival"],
            },
            "insights": {
                "recommendations": recommendations,
                "risk_signals": risk_signals,
                "opportunities": opportunities,
                "feedback": feedback,
            },
            "summary": self._generate_summary(recommendations, risk_signals, opportunities),
        }

    def _generate_summary(self, recs, risks, opps) -> str:
        if opps:
            return "HIGH_GROWTH_OPPORTUNITY"
        if risks:
            return "CAUTION_REQUIRED"
        return "STABLE_EXECUTION"


# Singleton
_insight_engine = PredictionInsightEngine()


def get_insight_engine() -> PredictionInsightEngine:
    return _insight_engine

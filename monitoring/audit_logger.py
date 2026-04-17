"""Audit Logger - Complete decision audit trail.

Every decision logged with full context for debugging, compliance, and trust.
Without audit logs, impossible to understand why decisions were made.
"""
from dataclasses import asdict
from datetime import datetime
from typing import Dict, Any, Optional
import json
import os

from monitoring.decision_engine import QualityDecision
from monitoring.causal_analyzer import QualitySignals


class DecisionAuditLogger:
    """Log every decision with complete context."""
    
    DEFAULT_LOG_PATH = "monitoring/decisions.log"
    
    def __init__(self, log_path: Optional[str] = None):
        self.log_path = log_path or self.DEFAULT_LOG_PATH
        self._ensure_dir()
    
    def _ensure_dir(self):
        """Ensure log directory exists."""
        dir_path = os.path.dirname(self.log_path)
        if dir_path and not os.path.exists(dir_path):
            os.makedirs(dir_path, exist_ok=True)
    
    def log_decision(
        self,
        decision: QualityDecision,
        signals: QualitySignals,
        version: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Log complete decision context."""
        
        audit_record = {
            "timestamp": datetime.now().isoformat(),
            "version": version,
            "decision": {
                "action": decision.action,
                "confidence": round(decision.confidence, 3),
                "reasons": decision.reasons,
                "human_review_required": decision.human_review_required
            },
            "signals": {
                "drift_value": signals.drift_value,
                "drift_critical": signals.drift_critical,
                "drift_warning": signals.drift_warning,
                "traffic_spike": signals.traffic_spike,
                "slo_breached": signals.slo_breached,
                "slo_name": signals.slo_name,
                "anomalies_count": len(signals.anomalies),
                "sample_size": signals.sample_size,
                "new_distribution_detected": signals.new_distribution_detected,
                "new_city_onboarded": signals.new_city_onboarded,
                "model_version_changed": signals.model_version_changed,
                "accuracy_degraded": signals.accuracy_degraded,
                "data_freshness_hours": signals.data_freshness_hours,
                "latency_p99": signals.latency_p99,
                "error_rate": signals.error_rate
            },
            "causal_analysis": {
                "root_cause": decision.causal_report.root_cause.name if decision.causal_report else "unknown",
                "causal_confidence": round(decision.causal_report.confidence, 3) if decision.causal_report else 0,
                "is_expected": decision.causal_report.is_expected_pattern if decision.causal_report else False,
                "contributing_factors": decision.causal_report.contributing_factors if decision.causal_report else [],
                "recommended_action": decision.causal_report.recommended_action if decision.causal_report else None
            },
            "system": {
                "control_plane_version": "2.0",
                "mode": os.getenv("CONTROL_PLANE_MODE", "unknown"),
                "hostname": os.getenv("HOSTNAME", "unknown")
            },
            "metadata": metadata or {}
        }
        
        # Persist to log file
        self._append_to_log(audit_record)
        
        # Also print for immediate visibility
        self._print_decision_summary(audit_record)
        
        return audit_record
    
    def _append_to_log(self, record: Dict[str, Any]):
        """Append record to log file."""
        try:
            with open(self.log_path, 'a') as f:
                f.write(json.dumps(record) + "\n")
        except Exception as e:
            print(f"⚠️ Could not write audit log: {e}")
    
    def _print_decision_summary(self, record: Dict[str, Any]):
        """Print decision summary to console."""
        decision = record["decision"]
        causal = record["causal_analysis"]
        
        emoji = {"BLOCK": "🚨", "ALERT_REVIEW": "⚠️", "PROCEED": "✅"}.get(
            decision["action"], "❓"
        )
        
        print(f"\n{emoji} DECISION: {decision['action']}")
        print(f"   Version: {record['version']}")
        print(f"   Confidence: {decision['confidence']:.0%}")
        print(f"   Root Cause: {causal['root_cause']}")
        print(f"   Reason: {decision['reasons'][0] if decision['reasons'] else 'N/A'}")
        
        if decision["human_review_required"]:
            print(f"   ⚠️ HUMAN REVIEW REQUIRED")
    
    def get_recent_decisions(
        self,
        count: int = 10,
        action_filter: Optional[str] = None
    ) -> list:
        """Get recent decisions from log."""
        if not os.path.exists(self.log_path):
            return []
        
        decisions = []
        try:
            with open(self.log_path, 'r') as f:
                for line in f:
                    try:
                        record = json.loads(line.strip())
                        if action_filter and record["decision"]["action"] != action_filter:
                            continue
                        decisions.append(record)
                    except json.JSONDecodeError:
                        continue
        except Exception as e:
            print(f"⚠️ Could not read audit log: {e}")
        
        # Return last N decisions (most recent last)
        return decisions[-count:] if decisions else []
    
    def get_decision_stats(
        self,
        since: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """Get statistics on decisions."""
        decisions = self.get_recent_decisions(count=10000)  # All available
        
        if since:
            decisions = [
                d for d in decisions
                if datetime.fromisoformat(d["timestamp"]) >= since
            ]
        
        if not decisions:
            return {"total": 0}
        
        by_action = {"BLOCK": 0, "ALERT_REVIEW": 0, "PROCEED": 0}
        for d in decisions:
            action = d["decision"]["action"]
            by_action[action] = by_action.get(action, 0) + 1
        
        avg_confidence = sum(d["decision"]["confidence"] for d in decisions) / len(decisions)
        human_reviews = sum(1 for d in decisions if d["decision"]["human_review_required"])
        
        # By root cause
        by_cause = {}
        for d in decisions:
            cause = d["causal_analysis"]["root_cause"]
            by_cause[cause] = by_cause.get(cause, 0) + 1
        
        return {
            "total": len(decisions),
            "by_action": by_action,
            "avg_confidence": round(avg_confidence, 3),
            "human_reviews": human_reviews,
            "by_root_cause": by_cause,
            "time_range": {
                "first": decisions[0]["timestamp"] if decisions else None,
                "last": decisions[-1]["timestamp"] if decisions else None
            }
        }
    
    def export_to_file(self, path: str, since: Optional[datetime] = None):
        """Export audit log to file."""
        decisions = self.get_recent_decisions(count=10000)
        
        if since:
            decisions = [
                d for d in decisions
                if datetime.fromisoformat(d["timestamp"]) >= since
            ]
        
        with open(path, 'w') as f:
            json.dump(decisions, f, indent=2)
        
        print(f"📋 Exported {len(decisions)} decisions to {path}")
    
    def search_by_version(self, version: str) -> list:
        """Search decisions by version."""
        all_decisions = self.get_recent_decisions(count=10000)
        return [d for d in all_decisions if d["version"] == version]
    
    def search_by_root_cause(self, root_cause: str) -> list:
        """Search decisions by root cause."""
        all_decisions = self.get_recent_decisions(count=10000)
        return [
            d for d in all_decisions
            if d["causal_analysis"]["root_cause"] == root_cause
        ]

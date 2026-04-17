"""Control Plane - Central orchestrator for quality decisions.

Coordinates all components:
- Causal Analyzer (why)
- Decision Engine (what)
- Learning Store (memory)
- Audit Logger (audit trail)
- Safety System (emergency controls)

Usage:
    control_plane = ControlPlane()
    decision = await control_plane.evaluate_release("v2.3.1")
    
    if decision.is_blocking():
        print("🚨 Release blocked - investigate")
"""
import asyncio
import os
from typing import Optional, Dict, Any
from datetime import datetime

from monitoring.causal_analyzer import CausalAnalyzer, QualitySignals
from monitoring.decision_engine import DecisionEngineV2, QualityDecision
from monitoring.learning_store import LearningStore
from monitoring.audit_logger import DecisionAuditLogger
from monitoring.safety import SafetySwitch, safety_check, HumanReviewQueue


class ControlPlane:
    """Central quality control orchestrator."""
    
    VERSION = "2.0"
    DEFAULT_MODE = "active"  # active | shadow
    
    def __init__(
        self,
        mode: Optional[str] = None,
        learning_store_path: Optional[str] = None,
        audit_log_path: Optional[str] = None
    ):
        self.mode = mode or os.getenv("CONTROL_PLANE_MODE", self.DEFAULT_MODE)
        self.shadow_log: list = []
        
        # Initialize components
        self.causal_analyzer = CausalAnalyzer()
        self.learning_store = LearningStore(learning_store_path)
        self.audit_logger = DecisionAuditLogger(audit_log_path)
        self.decision_engine = DecisionEngineV2(
            causal_analyzer=self.causal_analyzer,
            learning_store=self.learning_store,
            audit_logger=self.audit_logger
        )
        self.safety = SafetySwitch()
        self.review_queue = HumanReviewQueue()
        
        print(f"🎛️ Control Plane v{self.VERSION} initialized (mode: {self.mode})")
    
    async def evaluate_release(self, version: str) -> QualityDecision:
        """Evaluate a release for quality gates."""
        
        # Step 1: Safety check
        should_override, reason = safety_check(version)
        if should_override:
            return QualityDecision(
                action="PROCEED",
                confidence=1.0,
                reasons=[f"Emergency override: {reason}"],
                human_review_required=False,
                causal_report=None,
                version=version
            )
        
        # Step 2: Collect signals
        signals = await self._collect_signals(version)
        
        # Step 3: Make decision
        decision = await self.decision_engine.evaluate(signals, version)
        
        # Step 4: Shadow mode handling
        if self.mode == "shadow":
            self._log_shadow_decision(version, decision)
            # In shadow mode, always proceed but log what would have happened
            return QualityDecision(
                action="PROCEED",
                confidence=1.0,
                reasons=[f"Shadow mode - would have: {decision.action}"],
                human_review_required=False,
                causal_report=decision.causal_report,
                version=version
            )
        
        # Step 5: Active mode enforcement
        if decision.action == "BLOCK":
            await self._handle_block(version, decision)
        elif decision.human_review_required:
            self.review_queue.add(decision, version, priority="high")
        
        return decision
    
    async def _collect_signals(self, version: str) -> QualitySignals:
        """Collect quality signals from monitoring systems."""
        # In production, these would come from Prometheus/Grafana, logs, etc.
        # For now, we'll simulate realistic signals
        
        # This is a placeholder - real implementation would query:
        # - Drift metrics from validation system
        # - SLO metrics from observability
        # - Anomaly detections from ML system
        # - Traffic patterns from load balancer
        
        signals = QualitySignals(
            # Example: simulate normal conditions
            drift_value=0.05,
            drift_critical=False,
            drift_warning=False,
            traffic_spike=1.2,  # 20% increase
            slo_breached=False,
            slo_name=None,
            new_distribution_detected=False,
            new_city_onboarded=False,
            model_version_changed=False,
            accuracy_degraded=False,
            data_freshness_hours=1.0,
            latency_p99=250,
            error_rate=0.0005,
            sample_size=5000,
            anomalies=[]
        )
        
        return signals
    
    def _log_shadow_decision(self, version: str, decision: QualityDecision):
        """Log shadow mode decision."""
        self.shadow_log.append({
            "timestamp": datetime.now().isoformat(),
            "version": version,
            "decision": decision.to_dict(),
            "would_block": decision.is_blocking()
        })
        print(f"🔍 SHADOW: Would {decision.action} release {version}")
    
    async def _handle_block(self, version: str, decision: QualityDecision):
        """Handle blocked release."""
        print(f"🚨 RELEASE BLOCKED: {version}")
        print(f"   Reason: {decision.reasons[0] if decision.reasons else 'N/A'}")
        print(f"   Confidence: {decision.confidence:.0%}")
        
        # In production: trigger alert, page on-call
        # await self._trigger_alert(decision)
    
    async def record_incident_resolution(
        self,
        version: str,
        signals: QualitySignals,
        resolution: str,
        success: bool
    ):
        """Record incident resolution for learning."""
        causal = await self.causal_analyzer.analyze(signals)
        
        await self.learning_store.record(
            signals=signals,
            causal=causal,
            resolution=resolution,
            success=success,
            version=version
        )
    
    def get_status(self) -> Dict[str, Any]:
        """Get control plane status."""
        return {
            "version": self.VERSION,
            "mode": self.mode,
            "components": {
                "causal_analyzer": "ready",
                "decision_engine": "ready",
                "learning_store": f"{len(self.learning_store.entries)} entries",
                "audit_logger": "ready",
                "safety": "ready"
            },
            "recent_decisions": len(self.decision_engine.decision_history),
            "shadow_decisions": len(self.shadow_log) if self.mode == "shadow" else 0,
            "pending_reviews": len(self.review_queue.pending),
            "timestamp": datetime.now().isoformat()
        }
    
    def get_decision_stats(self) -> Dict[str, Any]:
        """Get decision statistics."""
        return self.decision_engine.get_decision_stats()
    
    def get_learning_stats(self) -> Dict[str, Any]:
        """Get learning statistics."""
        return self.learning_store.get_effectiveness_summary()
    
    def get_audit_stats(self) -> Dict[str, Any]:
        """Get audit statistics."""
        return self.audit_logger.get_decision_stats()
    
    def export_shadow_log(self, path: str):
        """Export shadow mode decisions."""
        import json
        with open(path, 'w') as f:
            json.dump(self.shadow_log, f, indent=2)
        print(f"📋 Exported {len(self.shadow_log)} shadow decisions to {path}")
    
    async def run_continuous_evaluation(self, interval_seconds: int = 300):
        """Run continuous evaluation loop."""
        print(f"🔄 Starting continuous evaluation (interval: {interval_seconds}s)")
        
        while True:
            try:
                # Evaluate current system state
                version = os.getenv("CURRENT_VERSION", "unknown")
                decision = await self.evaluate_release(version)
                
                print(f"✅ Evaluation complete: {decision.summary()}")
                
                # Wait for next interval
                await asyncio.sleep(interval_seconds)
                
            except Exception as e:
                print(f"⚠️ Evaluation error: {e}")
                await asyncio.sleep(interval_seconds)


# Convenience functions for CLI usage
def evaluate_version(version: str) -> QualityDecision:
    """Quick evaluate a version."""
    import asyncio
    
    cp = ControlPlane()
    return asyncio.run(cp.evaluate_release(version))


def check_status():
    """Print control plane status."""
    import asyncio
    
    cp = ControlPlane()
    status = cp.get_status()
    
    print("\n🎛️ Control Plane Status")
    print("=" * 40)
    print(f"Version: {status['version']}")
    print(f"Mode: {status['mode']}")
    print(f"\nComponents:")
    for name, state in status['components'].items():
        print(f"  {name}: {state}")
    print(f"\nStats:")
    print(f"  Recent decisions: {status['recent_decisions']}")
    print(f"  Pending reviews: {status['pending_reviews']}")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        if sys.argv[1] == "status":
            check_status()
        elif sys.argv[1] == "evaluate" and len(sys.argv) > 2:
            version = sys.argv[2]
            decision = evaluate_version(version)
            print(f"\n{decision.summary()}")
        else:
            print("Usage: python -m monitoring.control_plane [status|evaluate <version>]")
    else:
        check_status()

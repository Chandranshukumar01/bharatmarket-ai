"""Decision Engine v2 - Confidence-weighted decision intelligence.

Evolution from binary decisions to confidence-scored, causally-informed,
learning-enhanced decision system.
"""
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from datetime import datetime
import json
import os

from monitoring.causal_analyzer import (
    CausalAnalyzer, CausalReport, QualitySignals, RootCause
)


@dataclass
class QualityDecision:
    """Quality decision with confidence and reasoning."""
    action: str  # BLOCK, ALERT_REVIEW, PROCEED
    confidence: float  # 0-1
    reasons: List[str]
    human_review_required: bool
    causal_report: Optional[CausalReport]
    version: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize decision to dictionary."""
        return {
            "action": self.action,
            "confidence": round(self.confidence, 3),
            "reasons": self.reasons,
            "human_review_required": self.human_review_required,
            "root_cause": self.causal_report.root_cause.name if self.causal_report else "unknown",
            "is_expected": self.causal_report.is_expected_pattern if self.causal_report else False,
            "version": self.version,
            "timestamp": self.timestamp.isoformat()
        }
    
    def to_json(self) -> str:
        """Serialize decision to JSON."""
        return json.dumps(self.to_dict(), indent=2)
    
    def is_blocking(self) -> bool:
        """Check if decision blocks release."""
        return self.action == "BLOCK"
    
    def summary(self) -> str:
        """Human-readable summary."""
        emoji = {"BLOCK": "🚨", "ALERT_REVIEW": "⚠️", "PROCEED": "✅"}.get(self.action, "❓")
        return f"{emoji} {self.action} (confidence: {self.confidence:.0%}) - {self.reasons[0] if self.reasons else 'No reason'}"


class DecisionEngineV2:
    """Confidence-weighted decision intelligence."""
    
    # Decision thresholds
    HIGH_CONFIDENCE = 0.80
    MEDIUM_CONFIDENCE = 0.50
    LOW_CONFIDENCE = 0.30
    
    def __init__(
        self,
        causal_analyzer: Optional[CausalAnalyzer] = None,
        learning_store=None,  # Will be imported when implemented
        audit_logger=None
    ):
        self.causal_analyzer = causal_analyzer or CausalAnalyzer()
        self.learning_store = learning_store
        self.audit_logger = audit_logger
        self.decision_history: List[QualityDecision] = []
        
        # Threshold overrides from environment
        self.high_confidence = float(os.getenv("DECISION_HIGH_CONFIDENCE", self.HIGH_CONFIDENCE))
        self.medium_confidence = float(os.getenv("DECISION_MEDIUM_CONFIDENCE", self.MEDIUM_CONFIDENCE))
    
    async def evaluate(self, signals: QualitySignals, version: Optional[str] = None) -> QualityDecision:
        """Evaluate with confidence scoring."""
        
        # Get causal analysis
        causal = await self.causal_analyzer.analyze(signals)
        
        # Calculate decision confidence
        confidence = await self._calculate_confidence(signals, causal)
        
        # Check learning store for similar incidents
        recommended_action = None
        if self.learning_store:
            recommended_action = await self.learning_store.get_recommended_action(signals, causal)
        
        # Make decision based on signals + causality + confidence
        if self._should_block(signals, causal, confidence):
            decision = QualityDecision(
                action="BLOCK",
                confidence=confidence,
                reasons=self._generate_reasons(signals, causal, "block"),
                human_review_required=confidence < self.high_confidence,
                causal_report=causal,
                version=version
            )
        
        elif recommended_action == "rollback" or self._should_alert(signals, causal, confidence):
            decision = QualityDecision(
                action="ALERT_REVIEW",
                confidence=confidence,
                reasons=self._generate_reasons(signals, causal, "alert"),
                human_review_required=True,
                causal_report=causal,
                version=version
            )
        
        # Check if expected pattern (e.g., Diwali)
        elif causal.is_expected_pattern:
            decision = QualityDecision(
                action="PROCEED",
                confidence=confidence,
                reasons=[f"Expected pattern: {causal.root_cause.name}"] + causal.contributing_factors,
                human_review_required=False,
                causal_report=causal,
                version=version
            )
        
        else:
            decision = QualityDecision(
                action="PROCEED",
                confidence=confidence,
                reasons=["All signals within normal parameters"],
                human_review_required=False,
                causal_report=causal,
                version=version
            )
        
        # Store decision
        self.decision_history.append(decision)
        
        # Audit log
        if self.audit_logger:
            self.audit_logger.log_decision(decision, signals, version or "unknown")
        
        return decision
    
    def _should_block(self, signals: QualitySignals, causal: CausalReport, confidence: float) -> bool:
        """Determine if release should be blocked."""
        # Critical drift with high confidence it's a regression
        if signals.drift_critical and causal.root_cause == RootCause.MODEL_REGRESSION:
            return confidence > self.high_confidence
        
        # SLO breach with high confidence infrastructure issue
        if signals.slo_breached and causal.root_cause == RootCause.INFRASTRUCTURE_ISSUE:
            return confidence > self.high_confidence
        
        # Multiple anomalies with high confidence
        if len(signals.anomalies) >= 3 and confidence > self.high_confidence:
            return True
        
        # Pipeline lag blocking data freshness
        if causal.root_cause == RootCause.PIPELINE_LAG and signals.data_freshness_hours > 12:
            return confidence > self.medium_confidence
        
        return False
    
    def _should_alert(self, signals: QualitySignals, causal: CausalReport, confidence: float) -> bool:
        """Determine if human review needed."""
        # Warning drift with medium confidence
        if signals.drift_warning and confidence > self.medium_confidence:
            return True
        
        # Unknown cause (low confidence = need human)
        if causal.root_cause == RootCause.UNKNOWN:
            return True
        
        # Uncertain decision
        if self.LOW_CONFIDENCE < confidence < self.medium_confidence:
            return True
        
        # Distribution shift needs review
        if causal.root_cause == RootCause.DATA_DISTRIBUTION_SHIFT:
            return True
        
        return False
    
    async def _calculate_confidence(
        self,
        signals: QualitySignals,
        causal: CausalReport
    ) -> float:
        """Calculate overall decision confidence."""
        factors = []
        
        # Signal clarity (more data = higher confidence)
        if signals.sample_size > 1000:
            factors.append(0.90)
        elif signals.sample_size > 100:
            factors.append(0.70)
        elif signals.sample_size > 10:
            factors.append(0.50)
        else:
            factors.append(0.30)
        
        # Causal confidence
        factors.append(causal.confidence)
        
        # Pattern recognition
        if causal.is_expected_pattern:
            factors.append(0.95)
        
        # Signal consistency
        if signals.drift_critical and signals.slo_breached:
            factors.append(0.85)  # Multiple signals align
        elif signals.drift_critical and not signals.slo_breached:
            factors.append(0.60)  # Unclear if related
        
        # Historical match (from learning store)
        if self.learning_store:
            similar = await self.learning_store.find_similar(signals)
            if similar and similar.effectiveness_score > 0.7:
                factors.append(0.85)
        
        # Average confidence
        return sum(factors) / len(factors) if factors else 0.5
    
    def _generate_reasons(
        self,
        signals: QualitySignals,
        causal: CausalReport,
        action: str
    ) -> List[str]:
        """Generate human-readable reasons."""
        reasons = []
        
        if signals.drift_critical:
            reasons.append(f"Critical drift detected: {signals.drift_value:.2f}")
        elif signals.drift_warning:
            reasons.append(f"Warning drift detected: {signals.drift_value:.2f}")
        
        if signals.slo_breached:
            reasons.append(f"SLO breached: {signals.slo_name}")
        
        reasons.append(f"Root cause: {causal.root_cause.name}")
        reasons.extend(causal.contributing_factors[:2])  # Top 2 factors
        
        return reasons
    
    def get_decision_stats(self) -> Dict[str, Any]:
        """Get statistics on recent decisions."""
        if not self.decision_history:
            return {"total": 0}
        
        recent = self.decision_history[-100:]  # Last 100 decisions
        
        return {
            "total": len(recent),
            "by_action": {
                action: sum(1 for d in recent if d.action == action)
                for action in ["BLOCK", "ALERT_REVIEW", "PROCEED"]
            },
            "avg_confidence": sum(d.confidence for d in recent) / len(recent),
            "human_reviews": sum(1 for d in recent if d.human_review_required),
            "last_decision": recent[-1].timestamp.isoformat() if recent else None
        }
    
    def export_decisions(self, path: str):
        """Export decision history to file."""
        with open(path, 'w') as f:
            json.dump([d.to_dict() for d in self.decision_history], f, indent=2)


# Quick evaluation function for synchronous usage
def evaluate_quick(
    drift_value: float = 0.0,
    traffic_spike: float = 1.0,
    slo_breached: bool = False,
    sample_size: int = 100
) -> QualityDecision:
    """Quick evaluation without async."""
    import asyncio
    
    signals = QualitySignals(
        drift_value=drift_value,
        drift_critical=drift_value > 0.20,
        drift_warning=drift_value > 0.10,
        traffic_spike=traffic_spike,
        slo_breached=slo_breached,
        sample_size=sample_size
    )
    
    engine = DecisionEngineV2()
    return asyncio.run(engine.evaluate(signals))

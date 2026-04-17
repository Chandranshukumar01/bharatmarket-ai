"""Decision Intelligence Control Plane.

Self-validating quality system with:
- Causal analysis (why things happen)
- Confidence scoring (how sure we are)
- Learning store (system memory)
- Safety controls (emergency overrides)

Example:
    from monitoring import ControlPlane
    cp = ControlPlane(mode="shadow")
    decision = await cp.evaluate_release("v2.3.1")
"""

from monitoring.control_plane import ControlPlane
from monitoring.decision_engine import DecisionEngineV2, QualityDecision
from monitoring.causal_analyzer import CausalAnalyzer, QualitySignals, RootCause
from monitoring.metrics import metrics
try:
    from backend.infrastructure.circuit_breaker import CircuitBreaker, CircuitState, CircuitBreakerOpen
except ImportError:
    # Backend module not available in all contexts
    CircuitBreaker = None
    CircuitState = None
    CircuitBreakerOpen = None
from monitoring.autonomous_reliability import (
    AutonomousReliabilitySystem,
    ProductionIncident,
    TestEffectiveness,
    reliability_system
)
from monitoring.learning_store import LearningStore
from monitoring.audit_logger import DecisionAuditLogger
from monitoring.safety import SafetySwitch, HumanReviewQueue

__version__ = "2.0"

__all__ = [
    "ControlPlane",
    "DecisionEngineV2",
    "QualityDecision",
    "CausalAnalyzer",
    "QualitySignals",
    "RootCause",
    "LearningStore",
    "DecisionAuditLogger",
    "SafetySwitch",
    "HumanReviewQueue",
    "metrics",
    "AutonomousReliabilitySystem",
    "reliability_system",
]

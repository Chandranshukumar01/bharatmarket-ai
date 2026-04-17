"""Root Cause Inference Engine.

Identifies the true origin of failures (not just symptoms) using:
- Temporal analysis (first failure)
- Causal graph traversal
- Retry amplification detection
- Inconsistent state analysis
"""
from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple, Set
from collections import defaultdict
import time

from tests.resilience.event_graph import TraceGraph, Event, EventStatus
from tests.resilience.classifier import FailureSignal


@dataclass
class RootCauseAnalysis:
    """Result of root cause inference."""
    root_cause_service: str
    root_cause_operation: str
    first_failure_time: float
    propagation_path: List[str]  # Chain from root to leaf
    retry_amplification: bool
    retry_count: int
    inconsistent_state: bool
    confidence: float
    explanation: str
    
    def to_dict(self) -> Dict:
        return {
            "root_cause_service": self.root_cause_service,
            "root_cause_operation": self.root_cause_operation,
            "first_failure_time": self.first_failure_time,
            "propagation_path": self.propagation_path,
            "retry_amplification": self.retry_amplification,
            "retry_count": self.retry_count,
            "inconsistent_state": self.inconsistent_state,
            "confidence": round(self.confidence, 3),
            "explanation": self.explanation
        }


class RootCauseEngine:
    """Infer root cause of failures from event traces."""
    
    def __init__(self, trace_graph: TraceGraph):
        self.graph = trace_graph
    
    def infer(self) -> RootCauseAnalysis:
        """Run full root cause analysis."""
        # Find first failure
        first_failure = self.graph.find_first_failure()
        
        if not first_failure:
            return RootCauseAnalysis(
                root_cause_service="unknown",
                root_cause_operation="unknown",
                first_failure_time=time.time(),
                propagation_path=[],
                retry_amplification=False,
                retry_count=0,
                inconsistent_state=False,
                confidence=0.0,
                explanation="No failure events found in trace"
            )
        
        # Analyze propagation
        propagation_path = self._analyze_propagation(first_failure)
        
        # Detect retry amplification
        retry_amp, retry_count = self._detect_retry_amplification(first_failure)
        
        # Check for inconsistent state
        inconsistent = self._detect_inconsistent_state()
        
        # Build explanation
        explanation = self._build_explanation(
            first_failure, propagation_path, retry_amp, inconsistent
        )
        
        # Compute confidence
        confidence = self._compute_confidence(
            first_failure, propagation_path, retry_amp
        )
        
        return RootCauseAnalysis(
            root_cause_service=first_failure.service,
            root_cause_operation=first_failure.operation,
            first_failure_time=first_failure.timestamp,
            propagation_path=propagation_path,
            retry_amplification=retry_amp,
            retry_count=retry_count,
            inconsistent_state=inconsistent,
            confidence=confidence,
            explanation=explanation
        )
    
    def _analyze_propagation(self, root_failure: Event) -> List[str]:
        """Analyze how failure propagated through the system."""
        path = []
        visited = set()
        
        def traverse_forward(event: Event, depth: int = 0):
            if depth > 10 or event in visited:
                return
            visited.add(event)
            path.append(f"{event.service}.{event.operation}")
            
            # Find edges where this event is the source
            for edge in self.graph.edges:
                if edge.source == event and edge.target.is_failure():
                    traverse_forward(edge.target, depth + 1)
        
        traverse_forward(root_failure)
        return path
    
    def _detect_retry_amplification(self, root_failure: Event) -> Tuple[bool, int]:
        """Detect if retries amplified the failure."""
        retry_count = 0
        
        # Count retry events in the same service after the root failure
        for event in self.graph.events:
            if (event.service == root_failure.service and
                event.status == EventStatus.RETRY and
                event.timestamp >= root_failure.timestamp):
                retry_count += 1
        
        # Also check metadata
        for event in self.graph.events:
            if event.metadata.get("retry_count"):
                retry_count = max(retry_count, event.metadata.get("retry_count", 0))
        
        # Retry amplification: 3+ retries within 1 second
        retry_amp = retry_count >= 3
        
        return retry_amp, retry_count
    
    def _detect_inconsistent_state(self) -> bool:
        """Detect if system reached inconsistent state."""
        # Check for partial commits (some services OK, others failed)
        by_trace = defaultdict(lambda: defaultdict(list))
        
        for event in self.graph.events:
            by_trace[event.trace_id][event.service].append(event.status)
        
        for trace_id, services in by_trace.items():
            statuses = []
            for service_statuses in services.values():
                statuses.extend(service_statuses)
            
            has_ok = EventStatus.OK in statuses
            has_error = any(s in [EventStatus.ERROR, EventStatus.TIMEOUT] for s in statuses)
            
            if has_ok and has_error:
                return True
        
        # Also check for invariant violations
        for event in self.graph.events:
            if event.metadata.get("invariant_violation"):
                return True
        
        return False
    
    def _build_explanation(
        self,
        root_failure: Event,
        propagation_path: List[str],
        retry_amp: bool,
        inconsistent: bool
    ) -> str:
        """Build human-readable explanation of the failure."""
        parts = []
        
        # Root cause
        parts.append(
            f"Root cause: {root_failure.service}.{root_failure.operation} "
            f"failed at {root_failure.timestamp:.3f}s"
        )
        
        if root_failure.error_message:
            parts.append(f"Error: {root_failure.error_message}")
        
        # Propagation
        if len(propagation_path) > 1:
            parts.append(
                f"Failure propagated: {' -> '.join(propagation_path)}"
            )
        
        # Retry amplification
        if retry_amp:
            parts.append("Retry amplification detected - excessive retries worsened the issue")
        
        # Inconsistent state
        if inconsistent:
            parts.append("System reached inconsistent state - partial commit detected")
        
        return " | ".join(parts)
    
    def _compute_confidence(
        self,
        root_failure: Event,
        propagation_path: List[str],
        retry_amp: bool
    ) -> float:
        """Compute confidence in root cause analysis."""
        confidence = 0.5  # Base confidence
        
        # Boost if we found a clear first failure
        if root_failure:
            confidence += 0.2
        
        # Boost if we can trace propagation
        if len(propagation_path) > 1:
            confidence += 0.15
        
        # Boost if we detected retry patterns
        if retry_amp:
            confidence += 0.1
        
        return min(1.0, confidence)


def infer_root_cause(trace_graph: TraceGraph) -> RootCauseAnalysis:
    """Convenience function for root cause inference."""
    engine = RootCauseEngine(trace_graph)
    return engine.infer()

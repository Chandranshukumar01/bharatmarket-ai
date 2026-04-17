"""Multi-label Failure Signal Classifier.

Detects multiple simultaneous failure signals with confidence scores.

Key capabilities:
- Temporal reasoning (not just pattern matching)
- Multi-causal detection (failures have multiple signals)
- Confidence scoring
- Invariant violation detection
"""
from enum import Enum, auto
from typing import List, Dict, Set, Optional, Tuple
from dataclasses import dataclass
from collections import defaultdict
import re

from tests.resilience.event_graph import TraceGraph, Event, EventStatus


class FailureSignal(Enum):
    """Types of failure signals that can be detected."""
    TIMEOUT = auto()
    RETRY_STORM = auto()
    PARTIAL_COMMIT = auto()
    DEADLOCK = auto()
    RESOURCE_STARVATION = auto()
    CASCADE = auto()
    INVARIANT_BREACH = auto()
    CONNECTION_FAILURE = auto()
    THUNDERING_HERD = auto()
    SILENT_DATA_CORRUPTION = auto()


@dataclass
class FailureClassification:
    """Result of failure classification."""
    signals: List[FailureSignal]
    confidence: float  # 0.0 to 1.0
    root_cause: str
    cascade_path: List[str]
    invariants_broken: List[str]
    affected_services: List[str]
    first_failure_time: Optional[float]
    recommended_tests: List[str]
    
    def to_dict(self) -> Dict:
        return {
            "signals": [s.name for s in self.signals],
            "confidence": round(self.confidence, 3),
            "root_cause": self.root_cause,
            "cascade_path": self.cascade_path,
            "invariants_broken": self.invariants_broken,
            "affected_services": self.affected_services,
            "first_failure_time": self.first_failure_time,
            "recommended_tests": self.recommended_tests
        }


class FailureClassifier:
    """Multi-label failure signal classifier using temporal-causal reasoning."""
    
    def __init__(self, trace_graph: TraceGraph):
        self.graph = trace_graph
        self.signals: Set[FailureSignal] = set()
        self.confidence_scores: Dict[FailureSignal, float] = {}
        self.evidence: Dict[FailureSignal, List[str]] = defaultdict(list)
    
    def classify(self) -> FailureClassification:
        """Classify failure using temporal-causal analysis."""
        # Run all detection algorithms
        self._detect_timeout()
        self._detect_retry_storm()
        self._detect_partial_commit()
        self._detect_cascade()
        self._detect_invariant_breach()
        self._detect_resource_starvation()
        self._detect_thundering_herd()
        
        # Compute overall confidence
        confidence = self._compute_confidence()
        
        # Identify root cause
        root_cause = self._identify_root_cause()
        
        # Extract cascade path
        cascade_path = self._extract_cascade_path()
        
        # List broken invariants
        invariants = self._list_broken_invariants()
        
        # Get affected services
        affected = self._get_affected_services()
        
        # Find first failure time
        first_failure = self.graph.find_first_failure()
        first_time = first_failure.timestamp if first_failure else None
        
        # Generate recommended tests
        recommended = self._generate_recommended_tests()
        
        return FailureClassification(
            signals=list(self.signals),
            confidence=confidence,
            root_cause=root_cause,
            cascade_path=cascade_path,
            invariants_broken=invariants,
            affected_services=affected,
            first_failure_time=first_time,
            recommended_tests=recommended
        )
    
    def _detect_timeout(self):
        """Detect timeout patterns using temporal gaps."""
        gaps = self.graph.get_temporal_gaps()
        
        for gap, event1, event2 in gaps:
            if gap > 1.0:  # 1 second gap
                self.signals.add(FailureSignal.TIMEOUT)
                self.evidence[FailureSignal.TIMEOUT].append(
                    f"{gap:.2f}s gap between {event1.service} and {event2.service}"
                )
                score = min(1.0, gap / 5.0)  # Scale up to 5s
                self.confidence_scores[FailureSignal.TIMEOUT] = max(
                    self.confidence_scores.get(FailureSignal.TIMEOUT, 0),
                    score
                )
        
        # Also check for explicit timeout status
        for event in self.graph.events:
            if event.status == EventStatus.TIMEOUT:
                self.signals.add(FailureSignal.TIMEOUT)
                self.evidence[FailureSignal.TIMEOUT].append(
                    f"Explicit timeout in {event.service}:{event.operation}"
                )
                self.confidence_scores[FailureSignal.TIMEOUT] = 1.0
    
    def _detect_retry_storm(self):
        """Detect retry storm by counting retry events."""
        retry_counts = self.graph.get_retry_storm_signals()
        
        for service, count in retry_counts.items():
            if count >= 3:  # 3+ retries indicates storm
                self.signals.add(FailureSignal.RETRY_STORM)
                self.evidence[FailureSignal.RETRY_STORM].append(
                    f"{count} retries in {service}"
                )
                score = min(1.0, count / 10.0)
                self.confidence_scores[FailureSignal.RETRY_STORM] = max(
                    self.confidence_scores.get(FailureSignal.RETRY_STORM, 0),
                    score
                )
    
    def _detect_partial_commit(self):
        """Detect partial commit by checking for incomplete transactions."""
        # Look for patterns where some services succeed and others fail
        # within the same trace
        by_trace = defaultdict(lambda: defaultdict(list))
        
        for event in self.graph.events:
            by_trace[event.trace_id][event.service].append(event.status)
        
        for trace_id, services in by_trace.items():
            has_success = any(
                EventStatus.OK in statuses 
                for statuses in services.values()
            )
            has_failure = any(
                any(s in [EventStatus.ERROR, EventStatus.TIMEOUT] for s in statuses)
                for statuses in services.values()
            )
            
            if has_success and has_failure:
                self.signals.add(FailureSignal.PARTIAL_COMMIT)
                self.evidence[FailureSignal.PARTIAL_COMMIT].append(
                    f"Trace {trace_id[:8]}... has mixed success/failure"
                )
                self.confidence_scores[FailureSignal.PARTIAL_COMMIT] = 0.85
    
    def _detect_cascade(self):
        """Detect cascade failure using graph analysis."""
        cascades = self.graph.detect_cascade_pattern()
        
        if cascades:
            self.signals.add(FailureSignal.CASCADE)
            for cascade in cascades:
                self.evidence[FailureSignal.CASCADE].append(
                    f"Cascade: {' -> '.join(cascade)}"
                )
            # More cascades = higher confidence
            score = min(1.0, len(cascades) * 0.3 + 0.5)
            self.confidence_scores[FailureSignal.CASCADE] = score
    
    def _detect_invariant_breach(self):
        """Detect invariant violations from event metadata."""
        for event in self.graph.events:
            if event.metadata.get("invariant_violation"):
                self.signals.add(FailureSignal.INVARIANT_BREACH)
                inv = event.metadata.get("invariant_name", "unknown")
                self.evidence[FailureSignal.INVARIANT_BREACH].append(
                    f"Invariant breached: {inv}"
                )
                self.confidence_scores[FailureSignal.INVARIANT_BREACH] = 1.0
            
            # Check for known invariant patterns in error messages
            if event.error_message:
                if "budget" in event.error_message.lower() and "negative" in event.error_message.lower():
                    self.signals.add(FailureSignal.INVARIANT_BREACH)
                    self.evidence[FailureSignal.INVARIANT_BREACH].append(
                        f"Budget invariant violated in {event.service}"
                    )
                    self.confidence_scores[FailureSignal.INVARIANT_BREACH] = 0.9
    
    def _detect_resource_starvation(self):
        """Detect resource exhaustion patterns."""
        # Check for connection pool exhaustion patterns
        service_counts = defaultdict(int)
        for event in self.graph.events:
            service_counts[event.service] += 1
        
        # If many events from same service in short time, might be resource issue
        for service, count in service_counts.items():
            if count > 20:  # Threshold
                self.signals.add(FailureSignal.RESOURCE_STARVATION)
                self.evidence[FailureSignal.RESOURCE_STARVATION].append(
                    f"High event count ({count}) from {service}"
                )
                self.confidence_scores[FailureSignal.RESOURCE_STARVATION] = min(
                    1.0, count / 50.0
                )
    
    def _detect_thundering_herd(self):
        """Detect thundering herd (many simultaneous requests)."""
        # Group events by timestamp (100ms buckets)
        buckets = defaultdict(list)
        for event in self.graph.events:
            bucket_key = int(event.timestamp * 10)  # 100ms buckets
            buckets[bucket_key].append(event)
        
        for bucket, events in buckets.items():
            if len(events) >= 10:  # 10+ events in 100ms
                self.signals.add(FailureSignal.THUNDERING_HERD)
                self.evidence[FailureSignal.THUNDERING_HERD].append(
                    f"{len(events)} events in 100ms bucket"
                )
                score = min(1.0, len(events) / 20.0)
                self.confidence_scores[FailureSignal.THUNDERING_HERD] = max(
                    self.confidence_scores.get(FailureSignal.THUNDERING_HERD, 0),
                    score
                )
    
    def _compute_confidence(self) -> float:
        """Compute overall classification confidence."""
        if not self.signals:
            return 0.0
        
        # Average confidence across detected signals
        avg_conf = sum(self.confidence_scores.values()) / len(self.signals)
        
        # Boost confidence if multiple signals detected (multi-causal)
        if len(self.signals) > 1:
            avg_conf = min(1.0, avg_conf * 1.1)
        
        return round(avg_conf, 3)
    
    def _identify_root_cause(self) -> str:
        """Identify the root cause service/component."""
        first_failure = self.graph.find_first_failure()
        if first_failure:
            return f"{first_failure.service}.{first_failure.operation}"
        
        # If no explicit failure, look at longest cascade path origin
        cascades = self.graph.detect_cascade_pattern()
        if cascades:
            return cascades[0][0] if cascades[0] else "unknown"
        
        return "unknown"
    
    def _extract_cascade_path(self) -> List[str]:
        """Extract the cascade failure path."""
        cascades = self.graph.detect_cascade_pattern()
        
        if cascades:
            # Return longest cascade
            return max(cascades, key=len)
        
        return []
    
    def _list_broken_invariants(self) -> List[str]:
        """List all broken invariants."""
        broken = []
        
        for event in self.graph.events:
            if event.metadata.get("invariant_violation"):
                inv = event.metadata.get("invariant_name", "unknown")
                broken.append(inv)
        
        return broken
    
    def _get_affected_services(self) -> List[str]:
        """Get list of services affected by the failure."""
        affected = set()
        
        for event in self.graph.events:
            if event.is_failure():
                affected.add(event.service)
        
        # Also include services in cascade paths
        cascades = self.graph.detect_cascade_pattern()
        for cascade in cascades:
            affected.update(cascade)
        
        return list(affected)
    
    def _generate_recommended_tests(self) -> List[str]:
        """Generate recommended regression tests based on detected failures."""
        recommended = []
        
        if FailureSignal.CASCADE in self.signals:
            root = self._identify_root_cause()
            recommended.append(f"test_cascade_from_{root.replace('.', '_')}")
        
        if FailureSignal.TIMEOUT in self.signals:
            services = self._get_affected_services()
            for svc in services[:2]:
                recommended.append(f"test_{svc}_timeout_resilience")
        
        if FailureSignal.RETRY_STORM in self.signals:
            recommended.append("test_retry_backoff_jitter")
        
        if FailureSignal.INVARIANT_BREACH in self.signals:
            for inv in self._list_broken_invariants()[:2]:
                safe_name = re.sub(r'[^\w]', '_', inv)
                recommended.append(f"test_invariant_{safe_name}")
        
        return recommended


def classify_failure(trace_graph: TraceGraph) -> FailureClassification:
    """Convenience function to classify a trace graph."""
    classifier = FailureClassifier(trace_graph)
    return classifier.classify()

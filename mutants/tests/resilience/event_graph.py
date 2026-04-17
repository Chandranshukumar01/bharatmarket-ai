"""Event Graph Builder - Temporal-causal event graph for failure analysis.

Builds a graph from trace events to enable:
- Causal relationship inference
- Propagation path extraction
- Root cause identification
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
from enum import Enum
import time
from collections import defaultdict


class EventStatus(Enum):
    OK = "ok"
    ERROR = "error"
    TIMEOUT = "timeout"
    RETRY = "retry"
    PARTIAL = "partial"


@dataclass
class Event:
    """A single event in the distributed system trace."""

    service: str  # e.g., "db", "cache", "llm", "api"
    operation: str  # e.g., "write", "get", "generate"
    timestamp: float  # Unix timestamp
    status: EventStatus
    trace_id: str
    parent_id: Optional[str] = None
    duration_ms: float = 0.0
    metadata: Dict = field(default_factory=dict)
    error_message: Optional[str] = None

    def is_failure(self) -> bool:
        return self.status in [
            EventStatus.ERROR,
            EventStatus.TIMEOUT,
            EventStatus.PARTIAL,
        ]

    def __hash__(self):
        return hash((self.trace_id, self.timestamp, self.service, self.operation))

    def __eq__(self, other):
        if not isinstance(other, Event):
            return False
        return (
            self.trace_id == other.trace_id
            and self.timestamp == other.timestamp
            and self.service == other.service
            and self.operation == other.operation
        )


@dataclass
class CausalEdge:
    """Represents a causal relationship between two events."""

    source: Event
    target: Event
    edge_type: str  # "parent_child", "temporal", "dependency"
    confidence: float  # 0.0 to 1.0


class TraceGraph:
    """Temporal-causal graph of distributed system events."""

    def __init__(self, events: List[Event]):
        self.events = sorted(events, key=lambda e: e.timestamp)
        self.edges: List[CausalEdge] = []
        self._build_causal_edges()
        self._build_index()

    def _build_index(self):
        """Build lookup indexes for fast querying."""
        self._by_trace_id: Dict[str, List[Event]] = defaultdict(list)
        self._by_service: Dict[str, List[Event]] = defaultdict(list)
        self._failed_events: List[Event] = []

        for event in self.events:
            self._by_trace_id[event.trace_id].append(event)
            self._by_service[event.service].append(event)
            if event.is_failure():
                self._failed_events.append(event)

    def _build_causal_edges(self):
        """Infer causal relationships between events."""
        edges = []

        # Group by trace_id for within-trace analysis
        by_trace = defaultdict(list)
        for event in self.events:
            by_trace[event.trace_id].append(event)

        for trace_id, trace_events in by_trace.items():
            sorted_trace = sorted(trace_events, key=lambda e: e.timestamp)

            # Build parent-child edges
            event_map = {}
            for i, event in enumerate(sorted_trace):
                event_key = f"{event.service}:{event.operation}:{i}"
                event_map[event_key] = event

                if event.parent_id:
                    # Find parent event
                    for j, potential_parent in enumerate(sorted_trace[:i]):
                        parent_key = f"{potential_parent.service}:{potential_parent.operation}:{j}"
                        if (
                            parent_key == event.parent_id
                            or potential_parent.trace_id == event.parent_id
                        ):
                            edges.append(
                                CausalEdge(
                                    source=potential_parent,
                                    target=event,
                                    edge_type="parent_child",
                                    confidence=0.95,
                                )
                            )
                            break

            # Build temporal proximity edges (within 100ms)
            for i in range(len(sorted_trace) - 1):
                current = sorted_trace[i]
                next_event = sorted_trace[i + 1]
                time_diff = next_event.timestamp - current.timestamp

                if time_diff < 0.1:  # 100ms threshold
                    edges.append(
                        CausalEdge(
                            source=current,
                            target=next_event,
                            edge_type="temporal",
                            confidence=max(0.5, 1.0 - time_diff * 10),
                        )
                    )

        self.edges = edges

    def get_propagation_path(self, failed_event: Event) -> List[str]:
        """Extract the chain of services that led to a failure."""
        path = []
        visited = set()

        def traverse_backwards(event: Event, depth: int = 0):
            if depth > 10 or event in visited:  # Prevent infinite loops
                return
            visited.add(event)
            path.append(event.service)

            # Find edges where this event is the target
            for edge in self.edges:
                if edge.target == event and edge.confidence > 0.5:
                    traverse_backwards(edge.source, depth + 1)

        traverse_backwards(failed_event)
        return list(reversed(path))

    def find_first_failure(self) -> Optional[Event]:
        """Identify the earliest failure event in the trace."""
        if not self._failed_events:
            return None
        return min(self._failed_events, key=lambda e: e.timestamp)

    def detect_cascade_pattern(self) -> List[List[str]]:
        """Detect cascade failure patterns (chain of failures)."""
        cascades = []

        for failed_event in self._failed_events:
            path = self.get_propagation_path(failed_event)
            if len(path) >= 2:  # At least 2 services in chain
                cascades.append(path)

        return cascades

    def get_events_by_service(self, service: str) -> List[Event]:
        """Get all events for a specific service."""
        return self._by_service.get(service, [])

    def get_retry_storm_signals(self) -> Dict[str, int]:
        """Detect retry storm patterns by counting retries per service."""
        retry_counts = defaultdict(int)

        for event in self.events:
            if event.status == EventStatus.RETRY:
                retry_counts[event.service] += 1

        return dict(retry_counts)

    def get_temporal_gaps(self) -> List[Tuple[float, Event, Event]]:
        """Find unusual delays between events (potential timeouts)."""
        gaps = []

        for i in range(len(self.events) - 1):
            current = self.events[i]
            next_event = self.events[i + 1]
            gap = next_event.timestamp - current.timestamp

            # Flag gaps > 500ms as potential issues
            if gap > 0.5:
                gaps.append((gap, current, next_event))

        # Sort by gap size (descending) - sort by first element of tuple
        return sorted(gaps, key=lambda x: x[0], reverse=True)


def build_trace_from_test_result(test_result: dict) -> TraceGraph:
    """Build a TraceGraph from pytest test result data."""
    events = []

    # Extract trace information from test result
    trace_id = test_result.get("trace_id", f"trace-{time.time()}")

    # Convert test result events to Event objects
    for event_data in test_result.get("events", []):
        event = Event(
            service=event_data.get("service", "unknown"),
            operation=event_data.get("operation", "unknown"),
            timestamp=event_data.get("timestamp", time.time()),
            status=EventStatus(event_data.get("status", "ok")),
            trace_id=trace_id,
            parent_id=event_data.get("parent_id"),
            duration_ms=event_data.get("duration_ms", 0),
            metadata=event_data.get("metadata", {}),
            error_message=event_data.get("error_message"),
        )
        events.append(event)

    return TraceGraph(events)

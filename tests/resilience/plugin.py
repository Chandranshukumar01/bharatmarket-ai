"""Pytest plugin for Chaos Test integration.

Automatically captures test events, classifies failures, and generates reports.
"""
import pytest
import time
import json
from typing import Dict, List, Optional
from pathlib import Path

from tests.resilience import (
    Event,
    EventStatus,
    TraceGraph,
    classify_failure,
    infer_root_cause,
    get_report_generator,
    get_chaos_budget,
    FailureSignal
)


# Global state for the current test run
_current_trace_events: List[Event] = []
_test_classifications: List = []
_test_start_time: Optional[float] = None


def pytest_configure(config):
    """Configure pytest with chaos markers."""
    config.addinivalue_line("markers", "chaos: mark test as a chaos engineering test")
    config.addinivalue_line("markers", "invariant: mark test as an invariant test")
    config.addinivalue_line("markers", "resilience: mark test as a resilience test")
    config.addinivalue_line("markers", "latency: mark test as a latency chaos test")
    config.addinivalue_line("markers", "cost: mark test as a cost guardrail test")
    config.addinivalue_line("markers", "regression: mark test as a regression test")


def pytest_sessionstart(session):
    """Start of test session."""
    global _test_start_time
    _test_start_time = time.time()
    _current_trace_events.clear()
    _test_classifications.clear()


def pytest_runtest_setup(item):
    """Setup for each test."""
    # Capture test start event
    event = Event(
        service="test_runner",
        operation=item.name,
        timestamp=time.time(),
        status=EventStatus.OK,
        trace_id=f"test-{item.name}-{time.time()}",
        metadata={"test_nodeid": item.nodeid}
    )
    _current_trace_events.append(event)


def pytest_runtest_logreport(report):
    """Capture test result."""
    if report.when == "call":
        # Determine status
        if report.passed:
            status = EventStatus.OK
        elif report.failed:
            status = EventStatus.ERROR
        else:
            status = EventStatus.PARTIAL
        
        # Capture test end event
        event = Event(
            service="test_runner",
            operation=report.nodeid.split("::")[-1],
            timestamp=time.time(),
            status=status,
            trace_id=f"test-{report.nodeid}",
            duration_ms=getattr(report, 'duration', 0) * 1000,
            metadata={
                "outcome": report.outcome,
                "duration": getattr(report, 'duration', 0)
            },
            error_message=str(report.longrepr) if report.failed else None
        )
        _current_trace_events.append(event)


def pytest_sessionfinish(session, exitstatus):
    """End of test session - generate report."""
    if not _current_trace_events:
        return
    
    # Build trace graph
    graph = TraceGraph(_current_trace_events)
    
    # Classify failures
    if graph._failed_events:
        classification = classify_failure(graph)
        _test_classifications.append(classification)
        
        # Infer root cause
        root_cause = infer_root_cause(graph)
        
        # Print summary
        print("\n" + "="*60)
        print("CHAOS TEST INTELLIGENCE SUMMARY")
        print("="*60)
        print(f"Total events captured: {len(_current_trace_events)}")
        print(f"Failure signals detected: {[s.name for s in classification.signals]}")
        print(f"Root cause: {root_cause.root_cause_service}.{root_cause.root_cause_operation}")
        print(f"Confidence: {classification.confidence}")
        if root_cause.propagation_path:
            print(f"Propagation: {' -> '.join(root_cause.propagation_path)}")
        print("="*60 + "\n")
    
    # Generate report if chaos tests were run
    chaos_tests_run = any(
        "chaos" in str(event.operation).lower() 
        for event in _current_trace_events
    )
    
    if chaos_tests_run or graph._failed_events:
        try:
            generator = get_report_generator()
            
            # Build test results
            test_results = [
                {
                    "name": event.operation,
                    "status": "passed" if event.status == EventStatus.OK else "failed",
                    "duration_ms": event.duration_ms,
                    "timestamp": event.timestamp
                }
                for event in _current_trace_events
                if event.service == "test_runner"
            ]
            
            # Get budget
            budget = get_chaos_budget()
            
            # Generate report
            report = generator.generate(
                test_results=test_results,
                classifications=_test_classifications,
                budget=budget
            )
            
            # Save report
            report_path = generator.save_report(report, "chaos-report-latest.json")
            print(f"Chaos report saved to: {report_path}")
            
        except Exception as e:
            print(f"Warning: Could not generate chaos report: {e}")


# Fixture for chaos test intelligence
@pytest.fixture
def chaos_intelligence():
    """Provide chaos test intelligence utilities."""
    from tests.resilience import (
        Event,
        EventStatus,
        TraceGraph,
        classify_failure,
        infer_root_cause,
        FailureSignal
    )
    
    class ChaosIntelligence:
        def __init__(self):
            self.events: List[Event] = []
        
        def add_event(
            self,
            service: str,
            operation: str,
            status: str = "ok",
            metadata: Optional[Dict] = None,
            error_message: Optional[str] = None
        ):
            """Add an event to the trace."""
            event = Event(
                service=service,
                operation=operation,
                timestamp=time.time(),
                status=EventStatus(status),
                trace_id=f"trace-{time.time()}",
                metadata=metadata or {},
                error_message=error_message
            )
            self.events.append(event)
            _current_trace_events.append(event)
        
        def classify(self):
            """Classify current trace."""
            if not self.events:
                return None
            graph = TraceGraph(self.events)
            return classify_failure(graph)
        
        def analyze_root_cause(self):
            """Analyze root cause of current trace."""
            if not self.events:
                return None
            graph = TraceGraph(self.events)
            return infer_root_cause(graph)
    
    return ChaosIntelligence()

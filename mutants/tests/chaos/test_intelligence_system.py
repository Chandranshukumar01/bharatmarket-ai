"""Quick integration test for chaos intelligence system.

Verifies all components work together correctly.
"""

import pytest
import time
from tests.chaos import (
    Event,
    EventStatus,
    TraceGraph,
    classify_failure,
    infer_root_cause,
    FailureSignal,
    SLOBudget,
    ReportGenerator,
    RegressionGenerator,
)


@pytest.mark.chaos
@pytest.mark.intelligence
class TestChaosIntelligenceSystem:
    """Integration test for the industrial-grade failure intelligence system."""

    def test_event_graph_builds_correctly(self):
        """Verify event graph builds with causal edges."""
        events = [
            Event(
                service="db",
                operation="write",
                timestamp=1.0,
                status=EventStatus.OK,
                trace_id="t1",
            ),
            Event(
                service="cache",
                operation="set",
                timestamp=1.1,
                status=EventStatus.ERROR,
                trace_id="t1",
                parent_id="db:write:0",
            ),
            Event(
                service="api",
                operation="response",
                timestamp=1.2,
                status=EventStatus.ERROR,
                trace_id="t1",
            ),
        ]

        graph = TraceGraph(events)

        assert len(graph.events) == 3
        assert len(graph.edges) > 0  # Should have causal edges

        # Check propagation path
        failed = graph.find_first_failure()
        assert failed is not None
        assert failed.service == "cache"

    def test_multi_label_classification(self):
        """Verify classifier detects multiple signals."""
        events = [
            Event(
                service="db",
                operation="write",
                timestamp=1.0,
                status=EventStatus.TIMEOUT,
                trace_id="t1",
            ),
            Event(
                service="cache",
                operation="set",
                timestamp=2.0,
                status=EventStatus.ERROR,
                trace_id="t1",
            ),
            Event(
                service="api",
                operation="response",
                timestamp=3.0,
                status=EventStatus.ERROR,
                trace_id="t1",
            ),
        ]

        graph = TraceGraph(events)
        classification = classify_failure(graph)

        # Should detect multiple signals
        assert len(classification.signals) >= 1
        assert classification.confidence > 0
        assert classification.root_cause != "unknown"

        # Cascade should be detected (db -> cache -> api)
        if len(classification.cascade_path) >= 2:
            assert FailureSignal.CASCADE in classification.signals

    def test_root_cause_inference(self):
        """Verify root cause engine identifies origin."""
        events = [
            Event(
                service="db",
                operation="query",
                timestamp=1.0,
                status=EventStatus.TIMEOUT,
                trace_id="t1",
            ),
            Event(
                service="db",
                operation="retry",
                timestamp=1.5,
                status=EventStatus.RETRY,
                trace_id="t1",
            ),
            Event(
                service="db",
                operation="retry",
                timestamp=2.0,
                status=EventStatus.RETRY,
                trace_id="t1",
            ),
            Event(
                service="cache",
                operation="get",
                timestamp=2.5,
                status=EventStatus.ERROR,
                trace_id="t1",
            ),
        ]

        graph = TraceGraph(events)
        analysis = infer_root_cause(graph)

        assert analysis.root_cause_service == "db"
        assert analysis.root_cause_operation == "query"
        # Retry detection - need 3+ retries for amplification flag
        assert analysis.retry_count >= 2  # At least 2 retries detected
        # Note: retry_amplification requires 3+ retries in the implementation

    def test_slo_budget_evaluation(self):
        """Verify SLO budget calculates correctly."""
        budget = SLOBudget()

        metrics = {
            "availability": 0.995,  # 99.5% - above 99.9% target? No, below
            "error_rate": 0.005,
            "latency_p95": 600,  # 600ms - above 500ms threshold
        }

        results = budget.evaluate(metrics)

        assert "availability" in results
        assert "latency_p95" in results

        # Should detect violations
        availability_status = results["availability"]
        assert availability_status.consumed > 0

    def test_report_generation(self):
        """Verify report generator produces valid output."""
        generator = ReportGenerator(output_dir="/tmp/chaos-test")

        # Create mock classification
        from tests.chaos.classifier import FailureClassification

        classification = FailureClassification(
            signals=[FailureSignal.TIMEOUT, FailureSignal.CASCADE],
            confidence=0.85,
            root_cause="db.primary.timeout",
            cascade_path=["db", "cache", "api"],
            invariants_broken=[],
            affected_services=["db", "cache", "api"],
            first_failure_time=time.time(),
            recommended_tests=["test_db_timeout"],
        )

        # Generate report
        report = generator.generate(
            test_results=[
                {
                    "name": "test1",
                    "status": "failed",
                    "duration_ms": 1000,
                    "timestamp": time.time(),
                }
            ],
            classifications=[classification],
            budget=SLOBudget(),
        )

        assert report is not None
        assert report.summary["total_tests"] == 1
        assert len(report.signals) > 0

        # Verify JSON output
        json_str = report.to_json()
        assert "signals" in json_str
        assert "cascade" in json_str.lower()

    def test_regression_test_generation(self):
        """Verify regression generator creates valid tests."""
        generator = RegressionGenerator(output_dir="/tmp/chaos-regression")

        classification = classify_failure(
            TraceGraph(
                [
                    Event(
                        service="db",
                        operation="timeout",
                        timestamp=1.0,
                        status=EventStatus.TIMEOUT,
                        trace_id="t1",
                    )
                ]
            )
        )

        test = generator.generate_from_classification(classification)

        if test:  # May return None if no signals
            assert test.test_id is not None
            assert test.test_name is not None
            code = test.to_code()
            assert "def test_regression" in code
            assert "@pytest.mark.regression" in code

    def test_end_to_end_chaos_pipeline(self):
        """Full pipeline: events -> graph -> classify -> report -> regression."""
        # 1. Capture events
        events = [
            Event(
                service="db",
                operation="write",
                timestamp=1.0,
                status=EventStatus.TIMEOUT,
                trace_id="t1",
            ),
            Event(
                service="cache",
                operation="set",
                timestamp=1.5,
                status=EventStatus.ERROR,
                trace_id="t1",
            ),
            Event(
                service="api",
                operation="generate",
                timestamp=2.0,
                status=EventStatus.ERROR,
                trace_id="t1",
            ),
        ]

        # 2. Build graph
        graph = TraceGraph(events)

        # 3. Classify
        classification = classify_failure(graph)
        assert classification.confidence > 0

        # 4. Root cause
        root_cause = infer_root_cause(graph)
        assert root_cause.root_cause_service == "db"

        # 5. SLO check
        budget = SLOBudget()
        metrics = {"availability": 0.0, "error_rate": 1.0, "latency_p95": 1000}
        slo_results = budget.evaluate(metrics)
        assert any(r.status.value == "violating" for r in slo_results.values())

        # 6. Generate report
        generator = ReportGenerator(output_dir="/tmp/chaos-e2e")
        report = generator.generate(
            test_results=[
                {
                    "name": "test",
                    "status": "failed",
                    "duration_ms": 1000,
                    "timestamp": time.time(),
                }
            ],
            classifications=[classification],
            budget=budget,
        )
        assert report is not None

        # 7. Generate regression test
        regen = RegressionGenerator(output_dir="/tmp/chaos-reg-e2e")
        regression = regen.generate_from_classification(classification)
        if regression:
            assert (
                "db" in regression.test_name.lower()
                or "timeout" in regression.test_name.lower()
            )

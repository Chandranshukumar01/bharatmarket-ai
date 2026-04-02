"""Industrial-Grade Failure Intelligence System.

Provides temporal-causal failure analysis, multi-label classification,
root cause inference, and automated regression test generation.

Example usage:
    from tests.chaos import classify_failure, infer_root_cause, generate_report
    
    # Build trace graph from test events
    events = capture_test_events()
    graph = TraceGraph(events)
    
    # Classify failure
    classification = classify_failure(graph)
    print(f"Signals: {classification.signals}")
    print(f"Confidence: {classification.confidence}")
    
    # Infer root cause
    root_cause = infer_root_cause(graph)
    print(f"Root cause: {root_cause.root_cause_service}")
    
    # Generate report
    report = generate_report(classification, root_cause)
    report.save("chaos-report.json")
"""

from tests.chaos.event_graph import (
    Event,
    EventStatus,
    TraceGraph,
    CausalEdge,
    build_trace_from_test_result
)

from tests.chaos.classifier import (
    FailureSignal,
    FailureClassification,
    FailureClassifier,
    classify_failure
)

from tests.chaos.root_cause import (
    RootCauseAnalysis,
    RootCauseEngine,
    infer_root_cause
)

from tests.chaos.budget import (
    SLOBudget,
    SLOStatus,
    BudgetStatus,
    evaluate_slo_budget,
    get_chaos_budget
)

from tests.chaos.report import (
    ChaosReport,
    FailureCluster,
    ReportGenerator,
    get_report_generator
)

from tests.chaos.regression_generator import (
    RegressionTest,
    RegressionGenerator,
    generate_regression_tests,
    get_regression_generator
)

__all__ = [
    # Event Graph
    "Event",
    "EventStatus", 
    "TraceGraph",
    "CausalEdge",
    "build_trace_from_test_result",
    
    # Classification
    "FailureSignal",
    "FailureClassification",
    "FailureClassifier",
    "classify_failure",
    
    # Root Cause
    "RootCauseAnalysis",
    "RootCauseEngine",
    "infer_root_cause",
    
    # Budget
    "SLOBudget",
    "SLOStatus",
    "BudgetStatus",
    "evaluate_slo_budget",
    "get_chaos_budget",
    
    # Report
    "ChaosReport",
    "FailureCluster",
    "ReportGenerator",
    "get_report_generator",
    
    # Regression
    "RegressionTest",
    "RegressionGenerator",
    "generate_regression_tests",
    "get_regression_generator"
]

__version__ = "1.0.0"

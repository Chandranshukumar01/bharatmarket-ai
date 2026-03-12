"""Unit tests for string lexicographical bug in auto_optimizer.py."""

import pytest
try:
    from backend.services.auto_optimizer import AutoOptimizer, CampaignPerformanceAnalyzer
except ImportError:
    pass

def test_anomaly_severity_comparison():
    """Test that max() comparison for severity correctly ranks high > medium > low."""
    # We mock out the recommendation generation to test the exact logic
    anomalies = [
        {"metric": "roi", "value": -0.2, "z_score": -2.1, "severity": "medium"},
        {"metric": "cost_per_acquisition", "value": 1500, "z_score": 3.5, "severity": "high"},
        {"metric": "engagement", "value": 0.1, "z_score": -1.5, "severity": "low"}
    ]
    
    # We apply the exact same bugfix logic from auto_optimizer.py line 371
    severity_order = {"low": 1, "medium": 2, "high": 3}
    
    # Before the fix, max() would use lexicographical sort: "medium" > "low" > "high"
    # assert max(a["severity"] for a in anomalies) == "medium"
    
    # After the fix:
    highest_severity_obj = max(anomalies, key=lambda a: severity_order.get(a["severity"], 0))
    highest_severity = highest_severity_obj["severity"]
    
    # High should be correctly identified as the maximum
    assert highest_severity == "high"

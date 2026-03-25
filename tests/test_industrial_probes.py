"""Integration tests for 2026 Industrial Probes."""

import builtins
import subprocess
import json
import pytest
from pathlib import Path

# Fix Windows pytest ProactorEventLoop warning
import asyncio
if hasattr(asyncio, "WindowsSelectorEventLoopPolicy"):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


PROBE_DIR = Path("scripts/analytics")

def run_probe(script_name: str) -> dict:
    """Run a probe script and return parsed JSON."""
    script_path = PROBE_DIR / script_name
    result = subprocess.run(
        ["python", str(script_path)], 
        capture_output=True, 
        text=True,
        check=True
    )
    return json.loads(result.stdout)


def test_probe_resilience_structure():
    """Verify Resilience probe returns 2026 schema."""
    data = run_probe("probe_resilience.py")
    
    assert data["domain"] == "Resilience"
    assert "metrics" in data
    assert "total_incidents" in data["metrics"]
    assert "mttsh_seconds" in data["metrics"]


def test_probe_economics_structure():
    """Verify Economics probe returns CEAI & ROI."""
    data = run_probe("probe_economics.py")
    
    assert data["domain"] == "Economics"
    assert "ceai" in data["metrics"]
    assert "roi_analysis" in data["metrics"]
    assert "roi_per_1k_tokens" in data["metrics"]["roi_analysis"]


def test_probe_intelligence_structure():
    """Verify Intelligence probe checks IT Rules 2026 compliance."""
    data = run_probe("probe_intelligence.py")
    
    assert data["domain"] == "Governance"
    assert "compliance" in data
    assert data["compliance"]["it_rules_2026_active"] is True
    assert "dpdp_act_metrics" in data

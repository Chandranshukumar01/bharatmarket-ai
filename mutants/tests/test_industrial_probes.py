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
    """Verify Resilience probe returns 2026 schema with SRE standards."""
    data = run_probe("probe_resilience.py")
    
    assert data["domain"] == "Resilience"
    assert "metrics" in data
    assert "total_incidents" in data["metrics"]
    assert "mttsh_seconds" in data["metrics"]
    # 2026 SRE Standards
    assert "sre_standards_2026" in data
    assert data["sre_standards_2026"]["measurement_approach"] == "monte_carlo_simulation"
    assert data["sre_standards_2026"]["target_mttd_seconds"] == 60
    assert data["sre_standards_2026"]["target_mtta_seconds"] == 300
    assert data["sre_standards_2026"]["target_mttr_seconds"] == 1800
    assert "resilience_benchmarks_2026" in data


def test_probe_economics_structure():
    """Verify Economics probe returns 2026 CEAI, ROI & LLM benchmarks."""
    data = run_probe("probe_economics.py")
    
    assert data["domain"] == "Economics"
    assert "ceai" in data["metrics"]
    assert "roi_analysis" in data["metrics"]
    assert "roi_per_1k_tokens" in data["metrics"]["roi_analysis"]
    # 2026 LLM Benchmarks
    assert "llm_benchmarks_2026" in data
    assert data["llm_benchmarks_2026"]["benchmark_standard"] == "SWE-bench Verified"
    assert data["llm_benchmarks_2026"]["production_threshold"] == 80.0
    assert data["llm_benchmarks_2026"]["contamination_resistant_benchmark"] == "LiveCodeBench v6"
    assert "cost_optimization_2026" in data


def test_probe_intelligence_structure():
    """Verify Intelligence probe checks IT Rules 2026 & DPDPA 2026 compliance."""
    data = run_probe("probe_intelligence.py")
    
    assert data["domain"] == "Governance"
    assert "compliance" in data
    assert data["compliance"]["it_rules_2026_active"] is True
    # DPDPA 2026 Updates
    assert "dpdpa_2026_metrics" in data
    assert data["dpdpa_2026_metrics"]["retention_policy_years"] == 1
    assert data["dpdpa_2026_metrics"]["breach_notification_hours_dpdpa"] == 72
    assert data["dpdpa_2026_metrics"]["breach_notification_hours_cert_in"] == 6
    assert "security_standards_2026" in data


def test_probe_market_intelligence_structure():
    """Verify Market Intelligence probe returns 2026 Indian SME trends."""
    data = run_probe("probe_market_intelligence.py")
    
    assert data["domain"] == "Market Intelligence"
    # 2026 Market Overview
    assert "market_overview_2026" in data
    assert data["market_overview_2026"]["ad_spend_projection_inr_billion"] == 1476
    assert data["market_overview_2026"]["regional_language_growth"] == "68% → 75%"
    # Top 10 Trends
    assert "top_10_marketing_trends_2026" in data
    assert len(data["top_10_marketing_trends_2026"]) == 10
    assert data["top_10_marketing_trends_2026"][0]["trend"] == "Retail media advertising"
    # Festival Commerce
    assert "festival_commerce_2026" in data
    festivals = data["festival_commerce_2026"]["prime_opportunities"]
    assert any(f["festival"] == "Diwali" for f in festivals)
    # SME Opportunities
    assert "sme_opportunities_2026" in data
    assert "ipl_2026" in data["sme_opportunities_2026"]
    assert "quick_commerce" in data["sme_opportunities_2026"]
    # Regional Insights
    assert "regional_insights" in data
    assert "jaipur" in data["regional_insights"]
    assert "surat" in data["regional_insights"]

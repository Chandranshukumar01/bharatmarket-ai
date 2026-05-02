#!/usr/bin/env python3
"""
Enforce risk coverage gate in CI.
Fails the build if risk coverage is below threshold.
"""

import argparse
import json
import sys
from pathlib import Path


def load_coverage_report():
    """Load risk coverage report."""
    report_path = Path("reports/risk-coverage.json")
    if not report_path.exists():
        print(
            "❌ Risk coverage report not found. Run calculate_risk_coverage.py first."
        )
        sys.exit(1)

    with open(report_path) as f:
        return json.load(f)


def enforce_gate(min_coverage, report):
    """Enforce risk coverage gate."""
    metrics = report.get("metrics", {})
    coverage_pct = metrics.get("risk_coverage_percentage", 0)
    critical_pct = metrics.get("critical_coverage_percentage", 0)

    print(f"{'='*60}")
    print("RISK COVERAGE GATE CHECK")
    print(f"{'='*60}")
    print(f"Required: {min_coverage}%")
    print(f"Actual:   {coverage_pct:.1f}%")
    print(f"Critical: {critical_pct:.1f}%")
    print(f"{'='*60}")

    passed = True

    # Check overall coverage
    if coverage_pct < min_coverage:
        print(f"❌ FAIL: Risk coverage {coverage_pct:.1f}% < {min_coverage}%")
        passed = False
    else:
        print(f"✅ PASS: Risk coverage {coverage_pct:.1f}% >= {min_coverage}%")

    # Check critical coverage (must be 100%)
    if critical_pct < 100:
        print(
            f"❌ FAIL: Critical failure modes not fully protected ({critical_pct:.1f}%)"
        )
        passed = False
    else:
        print("✅ PASS: All critical failure modes protected")

    # Summary
    print(f"{'='*60}")
    if passed:
        print("✅ GATE PASSED - Risk coverage requirements met")
        return 0
    else:
        print("❌ GATE FAILED - Risk coverage below threshold")
        print("\nUnprotected failure modes:")
        for mode_id, mode in report.get("failure_modes", {}).items():
            if not mode.get("protected"):
                print(f"  - {mode_id}: {mode.get('name')}")
        return 1


def main():
    parser = argparse.ArgumentParser(description="Enforce risk coverage gate")
    parser.add_argument(
        "--min-coverage",
        type=float,
        default=90.0,
        help="Minimum required risk coverage percentage",
    )
    args = parser.parse_args()

    report = load_coverage_report()
    exit_code = enforce_gate(args.min_coverage, report)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()

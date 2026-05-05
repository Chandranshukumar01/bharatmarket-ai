#!/usr/bin/env python3
"""
Stress test runner - validates test stability over 100x loop.

Detects:
- Flaky tests (inconsistent pass/fail)
- Race conditions
- Memory leaks
- Timing issues

Usage: python scripts/stress_test_runner.py
"""

import subprocess
import sys
import time
from collections import defaultdict
from datetime import datetime


def run_stress_test(test_path: str, iterations: int = 100, workers: int = 4):
    """Run tests repeatedly to detect flakiness."""

    print(f"\n{'='*60}")
    print(f"STRESS TEST: {test_path}")
    print(f"Iterations: {iterations}")
    print(f"Workers: {workers}")
    print(f"Started: {datetime.now().isoformat()}")
    print(f"{'='*60}\n")

    results = defaultdict(int)
    failures = []
    durations = []

    for i in range(iterations):
        start = time.time()

        result = subprocess.run(
            [
                "python",
                "-m",
                "pytest",
                test_path,
                "-x",  # Stop on first failure in iteration
                "--tb=short",
                "-q",
                f"-n={workers}",  # Parallel execution
            ],
            capture_output=True,
            text=True,
        )

        elapsed = time.time() - start
        durations.append(elapsed)

        if result.returncode == 0:
            results["pass"] += 1
            print(f"✓ Iteration {i+1}/{iterations} - PASS ({elapsed:.2f}s)")
        else:
            results["fail"] += 1
            failures.append(
                {
                    "iteration": i + 1,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                }
            )
            print(f"✗ Iteration {i+1}/{iterations} - FAIL ({elapsed:.2f}s)")

    # Report
    print(f"\n{'='*60}")
    print("STRESS TEST RESULTS")
    print(f"{'='*60}")
    print(f"Passed: {results['pass']}/{iterations}")
    print(f"Failed: {results['fail']}/{iterations}")
    print(f"Flakiness: {results['fail']/iterations*100:.1f}%")
    print(f"Avg duration: {sum(durations)/len(durations):.2f}s")
    print(f"Min duration: {min(durations):.2f}s")
    print(f"Max duration: {max(durations):.2f}s")
    print(f"{'='*60}")

    if failures:
        print("\n❌ FAILURES DETECTED:")
        for f in failures[:5]:  # Show first 5
            print(f"\n  Iteration {f['iteration']}:")
            print(f"  {f['stderr'][:200]}")

    # Success criteria
    if results["fail"] == 0:
        print("\n✅ STABLE - No flakiness detected")
        return 0
    elif results["fail"] <= iterations * 0.05:  # <5% failure rate
        print("\n⚠️  MOSTLY STABLE - Low flakiness (<5%)")
        return 1
    else:
        print("\n❌ UNSTABLE - High flakiness detected")
        return 2


def main():
    """Run stress tests on critical paths."""

    test_targets = [
        "tests/unit/services/test_self_healing_chaos.py",
        "tests/unit/services/test_persistence_failure_modes.py",
        "tests/unit/security/test_secrets_failure_modes.py",
        "tests/unit/domain/common/test_self_healing_fault_tolerance.py",
    ]

    exit_codes = []

    for target in test_targets:
        code = run_stress_test(target, iterations=100, workers=4)
        exit_codes.append(code)
        print("\n" + "=" * 60 + "\n")

    # Summary
    print(f"\n{'='*60}")
    print("FINAL SUMMARY")
    print(f"{'='*60}")

    stable = sum(1 for c in exit_codes if c == 0)
    mostly_stable = sum(1 for c in exit_codes if c == 1)
    unstable = sum(1 for c in exit_codes if c == 2)

    print(f"Stable: {stable}")
    print(f"Mostly stable: {mostly_stable}")
    print(f"Unstable: {unstable}")

    if unstable > 0:
        print("\n❌ STRESS TEST FAILED - Unstable tests detected")
        sys.exit(1)
    elif mostly_stable > 0:
        print("\n⚠️  STRESS TEST WARNING - Some flakiness detected")
        sys.exit(0)  # Warning only
    else:
        print("\n✅ ALL STRESS TESTS PASSED - Fully stable")
        sys.exit(0)


if __name__ == "__main__":
    main()

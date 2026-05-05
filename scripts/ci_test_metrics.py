#!/usr/bin/env python3
"""CI Test Metrics Enforcement Script

Validates test suite health metrics and fails builds if thresholds are violated.

Metrics:
- REAL_TESTS: Unique logical test nodes (deduplicated, no params)
- EXECUTION_NODES: Total pytest collection count
- PARAM_RATIO: EXECUTION_NODES / REAL_TESTS (inflation factor)
- DUPLICATES: Tests collected via multiple paths
- ROOT_TESTS: Tests in mutants/tests/ root (structure debt)
- COLLECTION_ERRORS: Hard stop metric

Thresholds:
- PARAM_RATIO > 5.0 → FAIL
- DUPLICATES > 0 → FAIL (was WARN, now enforced)
- ROOT_TESTS > 0 → WARN (structure debt)
- COLLECTION_ERRORS > 0 → FAIL
"""

import subprocess
import sys
import re


def run_pytest_collect():
    """Run pytest collection and return output."""
    result = subprocess.run(
        ["pytest", "--collect-only", "-q"],
        capture_output=True,
        text=True,
        cwd="."
    )
    return result.stdout, result.stderr, result.returncode


def count_execution_nodes(stdout):
    """Count total execution nodes (5161 style number).
    
    Quiet mode outputs: 'path/to/test.py: 10' where 10 is test count.
    We need to sum the counts, not count the lines.
    """
    total = 0
    for line in stdout.split("\n"):
        if line.startswith("tests") or line.startswith("mutants"):
            # Parse "path: count" format from quiet mode
            if ": " in line:
                try:
                    count = int(line.split(": ")[1])
                    total += count
                except (ValueError, IndexError):
                    pass
    return total if total > 0 else len([l for l in stdout.split("\n") if l.startswith("tests") or l.startswith("mutants")])


def count_real_tests(stdout):
    """Count unique logical tests (strip parametrization)."""
    lines = [l for l in stdout.split("\n") if l.startswith("tests") or l.startswith("mutants")]
    # Remove parametrization brackets
    deduped = set()
    for line in lines:
        # Remove [param] suffix
        clean = re.sub(r'\[.*\]$', '', line)
        deduped.add(clean)
    return len(deduped)


def count_duplicates(stdout):
    """Count tests collected multiple times."""
    lines = [l for l in stdout.split("\n") if l.startswith("tests") or l.startswith("mutants")]
    clean_lines = [re.sub(r'\[.*\]$', '', l) for l in lines]
    from collections import Counter
    counts = Counter(clean_lines)
    duplicates = {k: v for k, v in counts.items() if v > 1}
    return len(duplicates), duplicates


def count_collection_errors(stderr):
    """Count collection errors."""
    error_patterns = [
        "ERROR collecting",
        "ImportError while importing",
        "ModuleNotFoundError",
        "!!!!!!!!!!!!!!! Interrupted:"
    ]
    errors = 0
    for pattern in error_patterns:
        if pattern in stderr:
            errors += stderr.count(pattern)
    return errors


def count_root_tests():
    """Count test files in mutants/tests/ root (structure debt)."""
    import os
    import glob
    root_tests = glob.glob("mutants/tests/test_*.py")
    return len(root_tests), root_tests


def main():
    """Main validation logic."""
    print("=" * 70)
    print("CI TEST METRICS VALIDATION")
    print("=" * 70)
    print("NOTE: This script may undercount - see pytest --collect-only for truth")
    
    stdout, stderr, returncode = run_pytest_collect()
    
    # Calculate metrics
    execution_nodes = count_execution_nodes(stdout)
    real_tests = count_real_tests(stdout)
    param_ratio = execution_nodes / real_tests if real_tests > 0 else 0
    duplicate_count, duplicates = count_duplicates(stdout)
    collection_errors = count_collection_errors(stderr)
    root_test_count, root_tests = count_root_tests()
    
    # Report
    print(f"\n[METRICS]")
    print(f"   EXECUTION_NODES:   {execution_nodes}")
    print(f"   REAL_TESTS:        {real_tests}")
    print(f"   PARAM_RATIO:       {param_ratio:.2f}x")
    print(f"   DUPLICATES:        {duplicate_count}")
    print(f"   ROOT_TESTS:        {root_test_count} (structure debt)")
    print(f"   COLLECTION_ERRORS: {collection_errors}")
    
    # Validation
    failed = False
    
    print(f"\n[VALIDATION]")
    
    if param_ratio > 5.0:
        print(f"   [FAIL] Param ratio {param_ratio:.2f}x exceeds 5.0x threshold")
        failed = True
    else:
        print(f"   [PASS] Param ratio {param_ratio:.2f}x within threshold")
    
    if duplicate_count > 0:
        print(f"   [FAIL] {duplicate_count} duplicate test(s) detected")
        for dup, count in list(duplicates.items())[:5]:
            print(f"      - {dup} ({count}x)")
        failed = True
    else:
        print(f"   [PASS] No duplicates detected")
    
    if root_test_count > 0:
        print(f"   [WARN] {root_test_count} test(s) in root (structure debt)")
        for rt in root_tests[:3]:
            print(f"      - {rt}")
        if root_test_count > 3:
            print(f"      ... and {root_test_count - 3} more")
    else:
        print(f"   [PASS] No root tests (clean structure)")
    
    if collection_errors > 0:
        print(f"   [FAIL] {collection_errors} collection error(s) detected")
        failed = True
    else:
        print(f"   [PASS] No collection errors")
    
    # Summary
    print(f"\n{'=' * 70}")
    if failed:
        print("[VALIDATION FAILED] - Build blocked")
        print(f"{'=' * 70}")
        sys.exit(1)
    else:
        print("[VALIDATION PASSED] - Build approved")
        print(f"{'=' * 70}")
        sys.exit(0)


if __name__ == "__main__":
    main()

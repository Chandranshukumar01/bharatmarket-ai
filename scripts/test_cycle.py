#!/usr/bin/env python3
"""
Test Cycle Management - BharatMarket AI

This script manages the test registry workflow:
1. Check coverage before writing tests
2. Register new tests
3. Detect duplicates
4. Update behavior maps

Usage:
    python scripts/test_cycle.py check    # Check coverage gaps
    python scripts/test_cycle.py status   # Show current state
    python scripts/test_cycle.py validate # Validate registry integrity
"""
import json
import sys
from pathlib import Path
from typing import Dict, List, Any, Tuple, Set

REGISTRY_PATH = Path("memory/TEST_REGISTRY.json")
STATE_PATH = Path("memory/TEST_STATE.md")


def load_registry() -> Dict[str, Any]:
    """Load the test registry."""
    if not REGISTRY_PATH.exists():
        print("❌ ERROR: TEST_REGISTRY.json not found")
        sys.exit(1)
    return json.loads(REGISTRY_PATH.read_text())


def check_coverage(registry: Dict[str, Any]) -> None:
    """Show coverage gaps and recommendations."""
    behaviors = registry.get("behaviors", {})
    tests = registry.get("tests", [])

    total = 0
    covered = 0
    critical_missing = []
    high_missing = []

    for module, items in behaviors.items():
        for behavior, info in items.items():
            total += 1
            if info.get("status") == "covered":
                covered += 1
            elif info.get("risk") == "critical":
                critical_missing.append(f"{module}/{behavior}")
            elif info.get("risk") == "high":
                high_missing.append(f"{module}/{behavior}")

    coverage_pct = (covered / total * 100) if total > 0 else 0

    print("=" * 60)
    print("TEST COVERAGE STATUS")
    print("=" * 60)
    print(f"\nTotal Behaviors: {total}")
    print(f"Covered: {covered}")
    print(f"Missing: {total - covered}")
    print(f"Coverage: {coverage_pct:.1f}%")
    print(f"Tests in Registry: {len(tests)}")

    if critical_missing:
        print(f"\n🔴 CRITICAL Missing ({len(critical_missing)}):")
        for item in critical_missing[:5]:
            print(f"  - {item}")

    if high_missing:
        print(f"\n🟠 HIGH Risk Missing ({len(high_missing)}):")
        for item in high_missing[:5]:
            print(f"  - {item}")

    # Recommend next cycle
    print("\n📋 RECOMMENDED NEXT CYCLE:")
    if critical_missing:
        target = critical_missing[0]
        print(f"  Target: {target}")
        print(f"  Estimated tests needed: 3-5")


def detect_duplicates(registry: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Detect potential duplicate tests."""
    tests = registry.get("tests", [])
    duplicates = []

    # Group by behavior covered
    behavior_tests: Dict[str, List[str]] = {}
    for test in tests:
        for behavior in test.get("covers", []):
            if behavior not in behavior_tests:
                behavior_tests[behavior] = []
            behavior_tests[behavior].append(test["id"])

    # Find behaviors with multiple tests
    for behavior, test_ids in behavior_tests.items():
        if len(test_ids) > 2:  # More than 2 tests for same behavior
            duplicates.append({
                "behavior": behavior,
                "tests": test_ids,
                "count": len(test_ids)
            })

    return duplicates


def check_behavior_balance(registry: Dict[str, Any]) -> Dict[str, Any]:
    """Check if behaviors have balanced coverage."""
    behaviors = registry.get("behaviors", {})

    orphaned = []  # status=covered but no tests
    excessive = []  # >3 tests per behavior
    untracked = []  # tests claim behavior but behavior doesn't exist

    for module, items in behaviors.items():
        for behavior, info in items.items():
            covered_by = info.get("covered_by", [])

            if info.get("status") == "covered" and not covered_by:
                orphaned.append(f"{module}/{behavior}")

            if len(covered_by) > 3:
                excessive.append(f"{module}/{behavior}: {len(covered_by)} tests")

    return {
        "orphaned": orphaned,
        "excessive": excessive,
        "untracked": untracked
    }


def validate_registry(registry: Dict[str, Any]) -> Tuple[bool, List[str], List[str]]:
    """Validate registry integrity. Returns (is_valid, errors, warnings)."""
    errors = []
    warnings = []

    tests = registry.get("tests", [])
    behaviors = registry.get("behaviors", {})

    # Check 1: All tests have required fields
    required_fields = ["id", "type", "module", "purpose", "covers", "status", "file", "function"]
    for test in tests:
        for field in required_fields:
            if field not in test:
                errors.append(f"Test {test.get('id', 'UNKNOWN')} missing field: {field}")

    # Check 2: Test IDs are unique
    ids = [t["id"] for t in tests]
    seen = set()
    for test_id in ids:
        if test_id in seen:
            errors.append(f"Duplicate test ID: {test_id}")
        seen.add(test_id)

    # Check 3: All covered behaviors exist in behavior map
    for test in tests:
        for behavior_path in test.get("covers", []):
            parts = behavior_path.split("/")
            if len(parts) == 2:
                module, behavior = parts
                if module not in behaviors or behavior not in behaviors.get(module, {}):
                    errors.append(f"Test {test['id']} references unknown behavior: {behavior_path}")

    # Check 4: Detect potential duplicates
    dupes = detect_duplicates(registry)
    if dupes:
        for d in dupes:
            warnings.append(f"Behavior '{d['behavior']}' has {d['count']} tests (possible duplication)")

    # Check 5: Behaviors marked covered have tests
    for module, items in behaviors.items():
        for behavior, info in items.items():
            if info.get("status") == "covered" and not info.get("covered_by"):
                errors.append(f"Behavior {module}/{behavior} marked covered but has no tests")

    # Check 6: Check for orphaned/excessive coverage
    balance = check_behavior_balance(registry)
    if balance["orphaned"]:
        for o in balance["orphaned"]:
            errors.append(f"Orphaned behavior: {o}")

    if balance["excessive"]:
        for e in balance["excessive"]:
            warnings.append(f"Excessive coverage: {e}")

    return len(errors) == 0, errors, warnings


def print_validation_report(is_valid: bool, errors: List[str], warnings: List[str]) -> None:
    """Print formatted validation report."""
    print("=" * 60)
    print("REGISTRY VALIDATION")
    print("=" * 60)

    if errors:
        print(f"\n❌ ERRORS ({len(errors)}):")
        for e in errors:
            print(f"  - {e}")

    if warnings:
        print(f"\n⚠️ WARNINGS ({len(warnings)}):")
        for w in warnings:
            print(f"  - {w}")

    if not errors and not warnings:
        print("\n✅ All checks passed!")

    print(f"\n{'VALID' if is_valid else 'INVALID'} - Registry is {'ready' if is_valid else 'NOT ready'} for test execution")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    command = sys.argv[1]
    registry = load_registry()

    if command == "check":
        check_coverage(registry)
    elif command == "status":
        check_coverage(registry)
        print("\n" + "=" * 60)
        is_valid, errors, warnings = validate_registry(registry)
        print_validation_report(is_valid, errors, warnings)
    elif command == "validate":
        is_valid, errors, warnings = validate_registry(registry)
        print_validation_report(is_valid, errors, warnings)
        sys.exit(0 if is_valid else 1)
    else:
        print(f"Unknown command: {command}")
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()

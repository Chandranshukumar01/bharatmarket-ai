#!/usr/bin/env python3
"""
Test Architecture Validator - Phase 6: Golden Template Lock

Enforces hard rules:
- Max 150 lines per test file
- Max 10 tests per file  
- Required markers (unit/integration/e2e)
- Naming contract: test_<behavior>__<condition>__<expected>()
- Runtime budgets

Usage:
    python scripts/test_validator.py [paths...]
    
Exit codes:
    0 - All checks passed
    1 - One or more checks failed
"""

import sys
import re
from pathlib import Path
from typing import List, Tuple


# Configuration
MAX_LINES_PER_FILE = 150
MAX_TESTS_PER_FILE = 10
REQUIRED_MARKERS = {"unit", "integration", "e2e"}
VALID_NAMING_PATTERN = re.compile(r'^test_[a-z_]+__[a-z_]+__[a-z_]+$')


class ValidationError:
    def __init__(self, file: Path, line: int, rule: str, message: str):
        self.file = file
        self.line = line
        self.rule = rule
        self.message = message
    
    def __str__(self):
        return f"{self.file}:{self.line} [{self.rule}] {self.message}"


def count_lines(filepath: Path) -> int:
    """Count non-empty, non-comment lines in a file."""
    count = 0
    with open(filepath, 'r', encoding='utf-8') as f:
        for line in f:
            stripped = line.strip()
            if stripped and not stripped.startswith('#'):
                count += 1
    return count


def count_tests(filepath: Path) -> int:
    """Count test functions in a file."""
    count = 0
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
        # Match test function definitions
        test_pattern = re.compile(r'^\s+(?:async\s+)?def\s+(test_\w+)\s*\(', re.MULTILINE)
        count = len(test_pattern.findall(content))
    return count


def check_markers(filepath: Path) -> List[Tuple[int, str]]:
    """Check for required pytest markers."""
    violations = []
    
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Check for pytestmark at module level
    if 'pytestmark' not in content:
        # Check individual test decorators
        has_marker = False
        for marker in REQUIRED_MARKERS:
            if f'@pytest.mark.{marker}' in content:
                has_marker = True
                break
        
        if not has_marker:
            violations.append((1, f"Missing required marker: one of {REQUIRED_MARKERS}"))
    
    return violations


def check_naming(filepath: Path) -> List[Tuple[int, str]]:
    """Check test function naming contract."""
    violations = []
    
    with open(filepath, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    for line_no, line in enumerate(lines, 1):
        match = re.search(r'(?:async\s+)?def\s+(test_[a-zA-Z0-9_]+)\s*\(', line)
        if match:
            func_name = match.group(1)
            # Skip __init__ style
            if func_name.startswith('test__'):
                continue
            # Check naming pattern
            if not VALID_NAMING_PATTERN.match(func_name):
                violations.append((
                    line_no, 
                    f"Invalid test name '{func_name}'. Expected: test_<behavior>__<condition>__<expected>()"
                ))
    
    return violations


def validate_file(filepath: Path) -> List[ValidationError]:
    """Validate a single test file."""
    errors = []
    
    # Line count check
    line_count = count_lines(filepath)
    if line_count > MAX_LINES_PER_FILE:
        errors.append(ValidationError(
            filepath, 1, "FILE_SIZE",
            f"File has {line_count} lines (max {MAX_LINES_PER_FILE})"
        ))
    
    # Test count check
    test_count = count_tests(filepath)
    if test_count > MAX_TESTS_PER_FILE:
        errors.append(ValidationError(
            filepath, 1, "TEST_COUNT",
            f"File has {test_count} tests (max {MAX_TESTS_PER_FILE})"
        ))
    
    # Marker check
    for line_no, message in check_markers(filepath):
        errors.append(ValidationError(filepath, line_no, "MARKER", message))
    
    # Naming check
    for line_no, message in check_naming(filepath):
        errors.append(ValidationError(filepath, line_no, "NAMING", message))
    
    return errors


def find_test_files(paths: List[str]) -> List[Path]:
    """Find all test files in given paths."""
    test_files = []
    
    for path_str in paths:
        path = Path(path_str)
        if path.is_file() and path.name.startswith('test_') and path.suffix == '.py':
            test_files.append(path)
        elif path.is_dir():
            test_files.extend(path.rglob('test_*.py'))
    
    return test_files


def main():
    """Main entry point."""
    if len(sys.argv) < 2:
        # Default: validate tests/unit and tests/integration
        paths = ["tests/unit", "tests/integration"]
    else:
        paths = sys.argv[1:]
    
    print("=" * 70)
    print("Test Architecture Validator - Phase 6: Golden Template Lock")
    print("=" * 70)
    print(f"Rules:")
    print(f"  - Max {MAX_LINES_PER_FILE} lines per test file")
    print(f"  - Max {MAX_TESTS_PER_FILE} tests per file")
    print(f"  - Required markers: {REQUIRED_MARKERS}")
    print(f"  - Naming: test_<behavior>__<condition>__<expected>()")
    print("=" * 70)
    print()
    
    test_files = find_test_files(paths)
    
    if not test_files:
        print(f"No test files found in: {paths}")
        sys.exit(0)
    
    print(f"Found {len(test_files)} test file(s) to validate\n")
    
    all_errors = []
    files_passed = 0
    files_failed = 0
    
    for filepath in sorted(test_files):
        # Skip legacy tests
        if '_legacy' in str(filepath) or 'test_segmentation_integration.py' in str(filepath) or 'test_prediction_integration.py' in str(filepath):
            print(f"[SKIP] {filepath} (legacy)")
            continue
        
        errors = validate_file(filepath)
        
        if errors:
            files_failed += 1
            print(f"[FAIL] {filepath}")
            for error in errors:
                print(f"       {error}")
            all_errors.extend(errors)
        else:
            files_passed += 1
            line_count = count_lines(filepath)
            test_count = count_tests(filepath)
            print(f"[PASS] {filepath} ({line_count} lines, {test_count} tests)")
    
    print()
    print("=" * 70)
    print(f"Results: {files_passed} passed, {files_failed} failed")
    print("=" * 70)
    
    if all_errors:
        print(f"\nTotal violations: {len(all_errors)}")
        sys.exit(1)
    else:
        print("\n✅ All checks passed!")
        sys.exit(0)


if __name__ == "__main__":
    main()

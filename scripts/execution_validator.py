#!/usr/bin/env python3
"""
Execution Validator - v5 REALITY CHECK LAYER

Ultimate safety check: actually run tests to verify merge safety.

For every merge candidate:
1. Run pytest on original files (baseline)
2. Generate simulated merge file
3. Run pytest on merged file
4. Compare coverage + assertions + failures
5. Approve only if no regression

Usage:
    python scripts/execution_validator.py <file1> <file2>
    python scripts/execution_validator.py --batch behavior_divergence_report.json

Exit codes:
    0 = Execution validation PASSED (safe to merge)
    1 = Execution validation FAILED (keep both)
    2 = Error
"""

import os
import sys
import json
import re
import tempfile
import subprocess
from pathlib import Path
from dataclasses import dataclass
from typing import Dict, List, Set, Tuple, Optional


@dataclass
class ExecutionResult:
    """Results from running pytest on a test file."""
    filepath: str
    tests_collected: int
    tests_passed: int
    tests_failed: int
    tests_skipped: int
    coverage_percent: float
    assertions_executed: int
    error_output: str
    execution_time: float


def run_pytest_with_coverage(test_path: Path, timeout: int = 60) -> ExecutionResult:
    """
    Run pytest with coverage on a test file.
    Returns execution metrics.
    """
    try:
        # Run pytest with coverage
        cmd = [
            'python', '-m', 'pytest',
            str(test_path),
            '-v',
            '--tb=short',
            '--cov=.',  # Coverage of current directory
            '--cov-report=term-missing',
            '--cov-fail-under=0',  # Don't fail on coverage
        ]
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(test_path.parent)
        )
        
        output = result.stdout + result.stderr
        
        # Parse results
        collected = re.search(r'collected (\d+) items', output)
        tests_collected = int(collected.group(1)) if collected else 0
        
        passed = len(re.findall(r'PASSED', output))
        failed = len(re.findall(r'FAILED', output))
        skipped = len(re.findall(r'SKIPPED', output))
        
        # Parse coverage
        coverage_match = re.search(r'TOTAL\s+\d+\s+\d+\s+(\d+)%', output)
        coverage_percent = float(coverage_match.group(1)) if coverage_match else 0.0
        
        # Count assertions (approximate via assert statements in output)
        assertions_executed = len(re.findall(r'assert', output))
        
        return ExecutionResult(
            filepath=str(test_path),
            tests_collected=tests_collected,
            tests_passed=passed,
            tests_failed=failed,
            tests_skipped=skipped,
            coverage_percent=coverage_percent,
            assertions_executed=assertions_executed,
            error_output=output if result.returncode != 0 else "",
            execution_time=0.0  # Could add timing if needed
        )
        
    except subprocess.TimeoutExpired:
        return ExecutionResult(
            filepath=str(test_path),
            tests_collected=0,
            tests_passed=0,
            tests_failed=0,
            tests_skipped=0,
            coverage_percent=0.0,
            assertions_executed=0,
            error_output="TIMEOUT: Test execution exceeded limit",
            execution_time=float(timeout)
        )
    except Exception as e:
        return ExecutionResult(
            filepath=str(test_path),
            tests_collected=0,
            tests_passed=0,
            tests_failed=0,
            tests_skipped=0,
            coverage_percent=0.0,
            assertions_executed=0,
            error_output=f"ERROR: {str(e)}",
            execution_time=0.0
        )


def count_assertions(filepath: Path) -> int:
    """Count assert statements in a test file (measures test strength)."""
    try:
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        
        # Count various assertion patterns
        assert_patterns = [
            r'\bassert\s+',  # Standard assert
            r'assertEqual\(',
            r'assertTrue\(',
            r'assertFalse\(',
            r'assertRaises\(',
            r'assertIsNone\(',
            r'assertIsNotNone\(',
            r'assertIn\(',
            r'assertNotIn\(',
            r'\.assert_called\(',
            r'\.assert_called_once\(',
            r'\.assert_called_with\(',
        ]
        
        total = 0
        for pattern in assert_patterns:
            matches = re.findall(pattern, content)
            total += len(matches)
        
        return total
        
    except Exception as e:
        print(f"Error counting assertions in {filepath}: {e}")
        return 0


def extract_test_functions_from_file(filepath: Path) -> Dict[str, str]:
    """Extract test function names and their source code."""
    try:
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        
        # Find all test functions with their content
        test_functions = {}
        
        # Match test function definitions and capture until next test/def/class
        pattern = r'(def\s+(test_\w+)\s*\([^)]*\):\s*(?:->\s*\w+\s*)?(.*?))(?=\n(?:def\s|class\s|@pytest|\Z))'
        matches = re.findall(pattern, content, re.DOTALL)
        
        for full_match, func_name, func_body in matches:
            test_functions[func_name] = full_match
        
        return test_functions
        
    except Exception as e:
        print(f"Error extracting functions from {filepath}: {e}")
        return {}


def generate_merged_test_file(
    file1: Path,
    file2: Path,
    output_path: Path
) -> bool:
    """
    Generate a merged test file combining unique tests from both files.
    Returns success status.
    """
    try:
        # Read both files
        with open(file1, 'r', encoding='utf-8', errors='ignore') as f:
            content1 = f.read()
        with open(file2, 'r', encoding='utf-8', errors='ignore') as f:
            content2 = f.read()
        
        # Extract imports from both (deduplicate)
        imports1 = set(re.findall(r'^(?:import|from)\s+.+$', content1, re.MULTILINE))
        imports2 = set(re.findall(r'^(?:import|from)\s+.+$', content2, re.MULTILINE))
        all_imports = sorted(imports1 | imports2)
        
        # Extract test functions
        funcs1 = extract_test_functions_from_file(file1)
        funcs2 = extract_test_functions_from_file(file2)
        
        # Find unique functions in file2 (not in file1)
        unique_to_file2 = set(funcs2.keys()) - set(funcs1.keys())
        
        # Generate merged content
        merged_content = "# AUTO-GENERATED MERGED TEST FILE\n# Source: {} + {}\n\n".format(
            file1.name, file2.name
        )
        
        # Add imports
        merged_content += "\n".join(all_imports)
        merged_content += "\n\n"
        
        # Add all functions from file1
        for func_name in sorted(funcs1.keys()):
            merged_content += funcs1[func_name] + "\n\n"
        
        # Add unique functions from file2
        for func_name in sorted(unique_to_file2):
            merged_content += "# MERGED FROM {}\n".format(file2.name)
            merged_content += funcs2[func_name] + "\n\n"
        
        # Write merged file
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(merged_content)
        
        return True
        
    except Exception as e:
        print(f"Error generating merged file: {e}")
        return False


def compare_execution_results(
    result1: ExecutionResult,
    result2: ExecutionResult,
    merged_result: ExecutionResult,
    file1: Path,
    file2: Path,
    merged_path: Path
) -> Dict[str, any]:
    """
    Compare execution results to detect regressions.
    
    Returns validation report with decision.
    """
    regressions = []
    
    # 0. ASSERTION COUNT CHECK (CRITICAL - test strength validation)
    assertions_before = count_assertions(file1) + count_assertions(file2)
    assertions_after = count_assertions(merged_path)
    
    if assertions_after < assertions_before:
        regressions.append({
            'type': 'assertion_weakening',
            'severity': 'HIGH',
            'details': f"Assertions: {assertions_before} → {assertions_after}",
            'reason': "Merged file has fewer assertions - test strength weakened"
        })
    
    # 1. Test count regression
    total_before = result1.tests_passed + result2.tests_passed
    total_after = merged_result.tests_passed
    
    if total_after < total_before:
        regressions.append({
            'type': 'test_count_regression',
            'severity': 'HIGH',
            'details': f"Tests passing: {total_before} → {total_after}",
            'reason': "Some tests failed in merged version"
        })
    
    # 2. Coverage regression
    max_before_coverage = max(result1.coverage_percent, result2.coverage_percent)
    if merged_result.coverage_percent < max_before_coverage * 0.95:  # Allow 5% drop
        regressions.append({
            'type': 'coverage_regression',
            'severity': 'MEDIUM',
            'details': f"Coverage: {max_before_coverage:.1f}% → {merged_result.coverage_percent:.1f}%",
            'reason': "Significant coverage drop in merged version"
        })
    
    # 3. New failures
    if merged_result.tests_failed > 0:
        regressions.append({
            'type': 'new_failures',
            'severity': 'HIGH',
            'details': f"{merged_result.tests_failed} tests failed in merged version",
            'reason': "Merge introduced test failures"
        })
    
    # 4. Import/execution errors
    if merged_result.error_output and "ImportError" in merged_result.error_output:
        regressions.append({
            'type': 'import_error',
            'severity': 'HIGH',
            'details': "Import errors in merged version",
            'reason': "Merge broke import structure"
        })
    
    # Decision
    high_severity = sum(1 for r in regressions if r['severity'] == 'HIGH')
    medium_severity = sum(1 for r in regressions if r['severity'] == 'MEDIUM')
    
    if high_severity >= 1:
        decision = 'KEEP_BOTH'
        reason = f"Execution regression: {regressions[0]['reason']}"
    elif medium_severity >= 2:
        decision = 'KEEP_BOTH'
        reason = "Multiple execution regressions"
    elif medium_severity == 1:
        decision = 'MERGE_WITH_REVIEW'
        reason = "Minor execution regression - review"
    else:
        decision = 'SAFE_MERGE'
        reason = f"Execution validation passed ({total_after} tests, {merged_result.coverage_percent:.1f}% coverage)"
    
    return {
        'decision': decision,
        'reason': reason,
        'regressions': regressions,
        'baseline_file1': {
            'tests': result1.tests_passed,
            'coverage': result1.coverage_percent
        },
        'baseline_file2': {
            'tests': result2.tests_passed,
            'coverage': result2.coverage_percent
        },
        'merged_result': {
            'tests': merged_result.tests_passed,
            'coverage': merged_result.coverage_percent,
            'failures': merged_result.tests_failed
        }
    }


def validate_merge_pair(file1: Path, file2: Path, dry_run: bool = True) -> Dict:
    """
    Full v5 validation: simulate merge and run tests.
    
    Returns validation report.
    """
    print(f"\n{'='*80}")
    print(f"v5 EXECUTION VALIDATION")
    print(f"{'='*80}")
    print(f"  File 1: {file1.name}")
    print(f"  File 2: {file2.name}")
    
    if dry_run:
        print(f"\n  [DRY-RUN] Skipping actual test execution")
        return {
            'decision': 'DRY_RUN',
            'reason': 'Dry run - no execution performed',
            'regressions': []
        }
    
    # Step 1: Run baseline tests
    print(f"\n  [1/4] Running baseline tests on {file1.name}...")
    result1 = run_pytest_with_coverage(file1)
    
    print(f"  [2/4] Running baseline tests on {file2.name}...")
    result2 = run_pytest_with_coverage(file2)
    
    # Step 2: Generate merged file
    print(f"  [3/4] Generating merged test file...")
    with tempfile.NamedTemporaryFile(
        mode='w',
        suffix='.py',
        prefix='merged_test_',
        delete=False
    ) as tmp:
        merged_path = Path(tmp.name)
    
    if not generate_merged_test_file(file1, file2, merged_path):
        return {
            'decision': 'KEEP_BOTH',
            'reason': 'Failed to generate merged file',
            'regressions': [{'type': 'generation_error', 'severity': 'HIGH'}]
        }
    
    # Step 3: Run merged tests
    print(f"  [4/4] Running tests on merged file...")
    merged_result = run_pytest_with_coverage(merged_path)
    
    # Step 4: Compare results
    validation = compare_execution_results(result1, result2, merged_result, file1, file2, merged_path)
    
    # Cleanup
    try:
        merged_path.unlink()
    except:
        pass
    
    # Print results
    print(f"\n  Baseline Results:")
    print(f"    {file1.name}: {result1.tests_passed} tests, {result1.coverage_percent:.1f}% coverage")
    print(f"    {file2.name}: {result2.tests_passed} tests, {result2.coverage_percent:.1f}% coverage")
    print(f"\n  Merged Results:")
    print(f"    Tests: {merged_result.tests_passed} passed, {merged_result.tests_failed} failed")
    print(f"    Coverage: {merged_result.coverage_percent:.1f}%")
    print(f"\n  Decision: {validation['decision']}")
    print(f"  Reason: {validation['reason']}")
    
    if validation['regressions']:
        print(f"\n  Regressions Detected ({len(validation['regressions'])}):")
        for reg in validation['regressions']:
            print(f"    [{reg['severity']}] {reg['type']}: {reg['reason']}")
    
    return validation


def batch_validate(report_path: Path, dry_run: bool = True) -> Dict:
    """Validate all merge candidates from a report."""
    print("=" * 80)
    print("v5 EXECUTION VALIDATION - BATCH MODE")
    print("=" * 80)
    
    # Load candidates
    with open(report_path) as f:
        report = json.load(f)
    
    results = {
        'safe_to_merge': [],
        'keep_both': [],
        'merge_with_review': []
    }
    
    # Process MERGE_WITH_REVIEW candidates
    candidates = report.get('merge_with_review', []) + report.get('safe_to_merge', [])
    
    for entry in candidates:
        keeper = Path(entry['keeper'])
        variant = Path(entry['variant'])
        
        if not keeper.exists() or not variant.exists():
            continue
        
        validation = validate_merge_pair(keeper, variant, dry_run=dry_run)
        
        result_entry = {
            'keeper': str(keeper),
            'variant': str(variant),
            'decision': validation['decision'],
            'regressions': validation['regressions']
        }
        
        if validation['decision'] == 'SAFE_MERGE':
            results['safe_to_merge'].append(result_entry)
        elif validation['decision'] == 'KEEP_BOTH':
            results['keep_both'].append(result_entry)
        else:
            results['merge_with_review'].append(result_entry)
    
    # Summary
    print("\n" + "=" * 80)
    print("v5 VALIDATION SUMMARY")
    print("=" * 80)
    print(f"\nSafe to merge: {len(results['safe_to_merge'])}")
    print(f"Keep both (regression): {len(results['keep_both'])}")
    print(f"Merge with review: {len(results['merge_with_review'])}")
    
    if results['keep_both']:
        print("\n[!] Regressions detected - these MUST NOT be merged:")
        for entry in results['keep_both']:
            print(f"  - {Path(entry['variant']).name}")
            print(f"    Reason: {entry['regressions'][0]['reason'] if entry['regressions'] else 'Execution regression'}")
    
    # Save report
    output_path = 'execution_validation_report.json'
    with open(output_path, 'w') as f:
        json.dump(results, f, indent=2)
    
    print(f"\nFull report saved to: {output_path}")
    
    return results


def main():
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python execution_validator.py <file1> <file2> [--execute]")
        print("  python execution_validator.py --batch <report.json> [--execute]")
        sys.exit(2)
    
    dry_run = '--execute' not in sys.argv
    
    if sys.argv[1] == '--batch':
        report_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path('behavior_divergence_report.json')
        results = batch_validate(report_path, dry_run=dry_run)
        
        if results['keep_both']:
            sys.exit(1)
        else:
            sys.exit(0)
    else:
        # Single pair
        file1 = Path(sys.argv[1])
        file2 = Path(sys.argv[2])
        
        if not file1.exists() or not file2.exists():
            print("Error: One or both files not found")
            sys.exit(2)
        
        validation = validate_merge_pair(file1, file2, dry_run=dry_run)
        
        if validation['decision'] == 'KEEP_BOTH':
            sys.exit(1)
        elif validation['decision'] == 'SAFE_MERGE':
            sys.exit(0)
        else:
            sys.exit(2)


if __name__ == "__main__":
    main()

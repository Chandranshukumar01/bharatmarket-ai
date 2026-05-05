#!/usr/bin/env python3
"""
Test Truth Pipeline - Single Source of Truth
============================================

ELIMINATES coverage confusion. ONE execution → ONE truth output.

Usage:
    python scripts/run_test_truth.py              # Full run
    python scripts/run_test_truth.py --quick       # Skip slow tests
    python scripts/run_test_truth.py --unit-only   # Unit tests only

Outputs:
    - Terminal: Human-readable coverage report
    - memory/registry/COVERAGE_TRUTH.json: Machine-readable truth
    - coverage_html/: HTML report (optional)

Rules:
    1. ALWAYS use coverage.py (never pytest --cov)
    2. ALWAYS erase old coverage first
    3. ALWAYS save machine-readable output
    4. NEVER trust cached/old reports

AI Agent Rule:
    - ONLY read from COVERAGE_TRUTH.json
    - NEVER estimate or infer coverage
    - If file missing → STOP and ask for run_test_truth.py execution
"""

import subprocess
import json
import sys
import re
from pathlib import Path
from datetime import datetime
import argparse

# Configuration
PROJECT_ROOT = Path("e:/MBA CSE project/bharatmarket-ai")
REGISTRY_DIR = PROJECT_ROOT / "memory" / "registry"
COVERAGE_TRUTH_FILE = REGISTRY_DIR / "COVERAGE_TRUTH.json"
HTML_OUTPUT_DIR = PROJECT_ROOT / "htmlcov_truth"

# Test directories
TEST_DIRS = {
    "unit": "tests/unit",
    "integration": "tests/integration",
    "e2e": "tests/e2e"
}


def run_command(cmd: str, description: str, timeout: int = 300) -> tuple:
    """Run shell command with proper error handling."""
    print(f"\n[EXEC] {description}")
    print(f"   Command: {cmd}")
    
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(PROJECT_ROOT)
        )
        
        if result.returncode != 0:
            print(f"   [WARNING] Exit code: {result.returncode}")
            if result.stderr:
                print(f"   [STDERR] {result.stderr[:500]}")
        else:
            print(f"   [OK] Success")
            
        return result.stdout, result.stderr, result.returncode
        
    except subprocess.TimeoutExpired:
        print(f"   [ERROR] Timeout after {timeout}s")
        return "", f"Timeout after {timeout}s", 1
    except Exception as e:
        print(f"   [ERROR] {e}")
        return "", str(e), 1


def extract_coverage_total(output: str) -> float:
    """Extract total coverage percentage from coverage report."""
    # Look for pattern: "TOTAL    xxx   yyy   zz%"
    lines = output.strip().split('\n')
    for line in reversed(lines):  # Check from end (TOTAL is usually last)
        if line.strip().startswith('TOTAL'):
            # Extract percentage
            match = re.search(r'(\d+)%', line)
            if match:
                return float(match.group(1))
    return 0.0


def extract_file_coverages(output: str) -> dict:
    """Extract per-file coverage from report."""
    file_coverage = {}
    lines = output.strip().split('\n')
    
    for line in lines:
        # Pattern: "apps/backend/domain/validators.py    45    3    93%"
        match = re.match(r'^(\S+\.py)\s+\d+\s+\d+\s+(\d+)%', line.strip())
        if match:
            filepath = match.group(1)
            percentage = int(match.group(2))
            file_coverage[filepath] = percentage
    
    return file_coverage


def find_zero_coverage_files(all_files: dict, threshold: int = 0) -> list:
    """Find files with 0% or low coverage."""
    zero_coverage = []
    for filepath, percentage in all_files.items():
        if percentage <= threshold:
            zero_coverage.append({
                "file": filepath,
                "coverage": percentage
            })
    return zero_coverage


def run_truth_pipeline(args) -> dict:
    """
    Execute the single truth pipeline.
    Returns truth object for JSON output.
    """
    print("=" * 70)
    print("TEST TRUTH PIPELINE - Single Source of Truth")
    print("=" * 70)
    print(f"Started: {datetime.now().isoformat()}")
    print(f"Project: {PROJECT_ROOT}")
    print()
    
    truth = {
        "schema_version": "1.0",
        "generated_at": datetime.now().isoformat(),
        "generator": "run_test_truth.py",
        "status": "running",
        "commands_used": [],
        "total_coverage": None,
        "file_coverage": {},
        "zero_coverage_files": [],
        "test_results": {},
        "errors": []
    }
    
    # Step 1: Erase old coverage
    stdout, stderr, rc = run_command(
        "coverage erase",
        "Erase old coverage data"
    )
    truth["commands_used"].append("coverage erase")
    if rc != 0:
        truth["errors"].append(f"coverage erase failed: {stderr}")
    
    # Step 2: Determine test target
    if args.unit_only:
        test_target = "tests/unit"
        print(f"\n[INFO] Running UNIT TESTS ONLY: {test_target}")
    elif args.quick:
        test_target = "tests/unit -x"  # Exit after first failure, skip slow
        print(f"\n[INFO] QUICK MODE: Running unit tests with -x (fail fast)")
    else:
        test_target = "tests/"
        print(f"\n[INFO] Running ALL TESTS: {test_target}")
    
    # Step 3: Run tests with coverage.py (NEVER use pytest --cov)
    print(f"\n[CRITICAL] Using coverage.py (not pytest --cov)")
    cmd = f"coverage run -m pytest {test_target} -v --tb=short"
    
    if args.quick:
        cmd += " --ignore=tests/e2e --ignore=tests/integration"
    
    stdout, stderr, rc = run_command(
        cmd,
        f"Run tests with coverage: {test_target}",
        timeout=600 if not args.quick else 120
    )
    
    truth["commands_used"].append(cmd)
    truth["test_results"]["raw_output"] = stdout[:2000]  # Truncated
    truth["test_results"]["exit_code"] = rc
    
    if rc != 0:
        truth["errors"].append(f"Test execution failed with code {rc}")
        print(f"\n[WARNING] Tests failed - coverage may be incomplete")
    
    # Step 4: Generate human-readable report
    print(f"\n{'='*70}")
    print("COVERAGE REPORT (Human Readable)")
    print("=" * 70)
    
    stdout, stderr, rc = run_command(
        "coverage report -m",
        "Generate coverage report (missing lines)"
    )
    
    truth["commands_used"].append("coverage report -m")
    
    if rc == 0 and stdout:
        print(stdout)
        truth["raw_report"] = stdout
        
        # Extract metrics
        total_coverage = extract_coverage_total(stdout)
        file_coverage = extract_file_coverages(stdout)
        
        truth["total_coverage"] = total_coverage
        truth["file_coverage"] = file_coverage
        
        # Find zero coverage files
        zero_cov = find_zero_coverage_files(file_coverage, threshold=0)
        truth["zero_coverage_files"] = zero_cov
        
        print(f"\n[INFO] Total Coverage: {total_coverage}%")
        print(f"[INFO] Files analyzed: {len(file_coverage)}")
        print(f"[INFO] Zero coverage files: {len(zero_cov)}")
        
    else:
        truth["errors"].append(f"coverage report failed: {stderr}")
        print(f"[ERROR] Could not generate report: {stderr}")
    
    # Step 5: Get machine-readable total
    stdout, stderr, rc = run_command(
        "coverage report --format=total",
        "Get machine-readable total"
    )
    
    truth["commands_used"].append("coverage report --format=total")
    
    if rc == 0 and stdout.strip():
        try:
            machine_total = float(stdout.strip())
            truth["machine_total"] = machine_total
            print(f"\n[MACHINE] Total: {machine_total}%")
        except ValueError:
            truth["errors"].append(f"Could not parse machine total: {stdout}")
    
    # Step 6: Generate HTML report (optional)
    if args.html:
        stdout, stderr, rc = run_command(
            f"coverage html -d {HTML_OUTPUT_DIR}",
            "Generate HTML report"
        )
        truth["commands_used"].append(f"coverage html -d {HTML_OUTPUT_DIR}")
        if rc == 0:
            print(f"\n[OK] HTML report: {HTML_OUTPUT_DIR}/index.html")
            truth["html_report"] = str(HTML_OUTPUT_DIR / "index.html")
    
    # Step 7: Final status
    truth["status"] = "completed" if not truth["errors"] else "completed_with_errors"
    truth["completed_at"] = datetime.now().isoformat()
    
    return truth


def save_truth(truth: dict):
    """Save truth object to JSON for AI/registry consumption."""
    REGISTRY_DIR.mkdir(parents=True, exist_ok=True)
    
    with open(COVERAGE_TRUTH_FILE, 'w') as f:
        json.dump(truth, f, indent=2)
    
    print(f"\n{'='*70}")
    print("TRUTH SAVED")
    print("=" * 70)
    print(f"File: {COVERAGE_TRUTH_FILE}")
    print(f"Coverage: {truth.get('total_coverage', 'N/A')}%")
    print(f"Status: {truth['status']}")
    print()
    print("AI AGENT RULE:")
    print("  - ONLY read from COVERAGE_TRUTH.json")
    print("  - NEVER estimate coverage")
    print("  - If file missing → STOP and request run_test_truth.py")


def main():
    parser = argparse.ArgumentParser(
        description='Test Truth Pipeline - Single Source of Truth',
        epilog='ALWAYS use this script. NEVER use pytest --cov directly.'
    )
    parser.add_argument('--quick', action='store_true',
                        help='Quick mode: unit tests only, fail fast')
    parser.add_argument('--unit-only', action='store_true',
                        help='Run only unit tests')
    parser.add_argument('--html', action='store_true',
                        help='Generate HTML report')
    parser.add_argument('--dry-run', action='store_true',
                        help='Show what would be done')
    
    args = parser.parse_args()
    
    if args.dry_run:
        print("[DRY RUN] Would execute:")
        print("  1. coverage erase")
        print("  2. coverage run -m pytest tests/")
        print("  3. coverage report -m")
        print("  4. coverage report --format=total")
        print("  5. Save to COVERAGE_TRUTH.json")
        sys.exit(0)
    
    # Run pipeline
    truth = run_truth_pipeline(args)
    
    # Save truth
    save_truth(truth)
    
    # Exit with appropriate code
    if truth["status"] == "completed":
        print(f"\n{'='*70}")
        print("✅ TRUTH PIPELINE COMPLETE")
        print("=" * 70)
        print(f"Coverage: {truth.get('total_coverage', 'N/A')}%")
        sys.exit(0)
    else:
        print(f"\n{'='*70}")
        print("⚠️ TRUTH PIPELETE COMPLETE (WITH WARNINGS)")
        print("=" * 70)
        print(f"Coverage: {truth.get('total_coverage', 'N/A')}%")
        print(f"Errors: {len(truth['errors'])}")
        sys.exit(1)


if __name__ == '__main__':
    main()

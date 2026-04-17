#!/usr/bin/env python3
"""
Pre-commit hook for test intelligence validation.
Blocks commits that introduce new duplicate test patterns.
"""

import json
import subprocess
import sys
from pathlib import Path

def run_test_intelligence():
    """Run the test intelligence engine and return results."""
    print("🔍 Running Test Intelligence Engine...")
    
    result = subprocess.run(
        ['python', 'tests/unit/coverage_intelligence_engine.py'],
        capture_output=True,
        text=True
    )
    
    if result.returncode != 0:
        print("❌ Test Intelligence Engine failed to run")
        print(result.stderr)
        return None
    
    return True

def load_report():
    """Load the intelligence report."""
    report_path = Path('tests/unit/test_intelligence_report.json')
    
    if not report_path.exists():
        print("❌ Report not found")
        return None
    
    with open(report_path) as f:
        return json.load(f)

def check_thresholds(report):
    """Check if duplicate counts exceed thresholds."""
    summary = report.get('summary', {})
    
    thresholds = {
        'total_actionable': 1500,
        'true_duplicates': 600,
        'fragmented_tests': 500,
        'cross_file_duplicates': 300,
    }
    
    failed = False
    
    print("\n📊 Test Intelligence Results:")
    print("-" * 40)
    
    for key, threshold in thresholds.items():
        value = summary.get(key, 0)
        status = "✅" if value <= threshold else "❌"
        print(f"{status} {key}: {value} (threshold: {threshold})")
        
        if value > threshold:
            failed = True
    
    print("-" * 40)
    
    return not failed

def main():
    """Main hook entry point."""
    # Check if .coverage exists from previous run
    coverage_file = Path('.coverage')
    
    if not coverage_file.exists():
        print("⚠️  No coverage data found. Run tests with coverage first:")
        print("   pytest tests/unit --cov=backend --cov-context=test")
        print("\n📝 Skipping intelligence check (no coverage data)")
        return 0
    
    # Run intelligence engine
    if not run_test_intelligence():
        return 1
    
    # Load report
    report = load_report()
    if not report:
        return 1
    
    # Check thresholds
    if check_thresholds(report):
        print("\n✅ Test intelligence check passed!")
        return 0
    else:
        print("\n❌ Test intelligence check FAILED")
        print("\n📋 Action Required:")
        print("   1. Review: tests/unit/TEST_INTELLIGENCE_REPORT.md")
        print("   2. Fix: Merge fragmented tests, delete true duplicates")
        print("   3. Commit: After reducing duplicate count")
        print("\n💡 Tip: Use --no-verify to bypass (not recommended)")
        return 1

if __name__ == '__main__':
    sys.exit(main())

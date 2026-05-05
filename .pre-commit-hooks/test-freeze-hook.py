#!/usr/bin/env python3
"""
PRE-COMMIT HOOK: Test Generation Freeze Enforcement

Blocks commits that add new test files or functions during freeze period.

Usage (in .pre-commit-config.yaml):
    - repo: local
      hooks:
        - id: test-freeze
          name: Test Generation Freeze Check
          entry: python .pre-commit-hooks/test-freeze-hook.py
          language: system
          pass_filenames: true
          files: 'tests/.*\.py$'
"""

import json
import re
import sys
from pathlib import Path


def load_freeze_log():
    """Load freeze log to check status."""
    freeze_path = Path("e:/MBA CSE project/bharatmarket-ai/memory/test/TEST_FREEZE_LOG.json")
    if freeze_path.exists():
        return json.loads(freeze_path.read_text())
    return None


def check_new_tests_in_staged_files(files):
    """Check if staged files contain new test functions."""
    import subprocess
    
    new_tests = []
    
    for file_path in files:
        if not file_path.endswith('.py'):
            continue
        if 'test_' not in file_path:
            continue
            
        # Get staged diff for this file
        try:
            result = subprocess.run(
                ["git", "diff", "--cached", "--no-ext-diff", "-U0", file_path],
                capture_output=True,
                text=True
            )
            
            diff = result.stdout
            
            # Look for added test functions
            for line in diff.split('\n'):
                if line.startswith('+') and 'def test_' in line:
                    # Extract test name
                    match = re.search(r'def\s+(test_\w+)', line)
                    if match:
                        test_name = match.group(1)
                        new_tests.append({
                            'file': file_path,
                            'test': test_name
                        })
                        
        except Exception as e:
            print(f"Warning: Could not check {file_path}: {e}")
            
    return new_tests


def main():
    """Main hook logic."""
    freeze_log = load_freeze_log()
    
    if not freeze_log:
        print("⚠️  Could not load freeze log, allowing commit")
        sys.exit(0)
    
    schema = freeze_log.get("_schema", {})
    rules = freeze_log.get("freeze_rules", {})
    
    # Check if freeze is active
    if schema.get("freeze_status") != "ACTIVE":
        sys.exit(0)  # No freeze, allow
        
    # Check if new tests are allowed
    if rules.get("new_tests_allowed", False):
        sys.exit(0)  # New tests allowed
    
    # Get staged files
    import subprocess
    result = subprocess.run(
        ["git", "diff", "--cached", "--name-only"],
        capture_output=True,
        text=True
    )
    
    staged_files = result.stdout.strip().split('\n')
    test_files = [f for f in staged_files if f.startswith('tests/') and f.endswith('.py')]
    
    if not test_files:
        sys.exit(0)  # No test files changed
    
    # Check for new test functions
    new_tests = check_new_tests_in_staged_files(test_files)
    
    if new_tests:
        print("\n" + "="*60)
        print("🚫 TEST GENERATION FREEZE ACTIVE")
        print("="*60)
        print(f"\nFreeze reason: {schema.get('freeze_reason', 'Unknown')}")
        print("\nNew test functions detected in staged files:")
        
        for test in new_tests:
            print(f"  ❌ {test['file']}::{test['test']}")
            
        print("\n⚠️  ACTION REQUIRED:")
        print("   1. Remove new test functions OR")
        print("   2. Get freeze exemption OR")
        print("   3. Complete consolidation first")
        print("\n   See: memory/test/TEST_FREEZE_LOG.json")
        print("   Run: python scripts/test_governance/consolidate_duplicates.py --report")
        print("\n" + "="*60)
        
        sys.exit(1)
    
    sys.exit(0)


if __name__ == "__main__":
    main()

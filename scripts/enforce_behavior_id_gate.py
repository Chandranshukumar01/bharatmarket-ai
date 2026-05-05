#!/usr/bin/env python3
"""
Pre-test creation gate - enforce BEHAVIOR_ID existence check
"""

import json
import re
from pathlib import Path

BASE_PATH = Path('e:/MBA CSE project/bharatmarket-ai')
REGISTRY_PATH = BASE_PATH / 'memory/test/BEHAVIOR_REGISTRY.json'

def load_registry():
    """Load existing behavior IDs from registry"""
    with open(REGISTRY_PATH) as f:
        registry = json.load(f)
    return set(registry['behaviors'].keys())

def validate_test_file(filepath, existing_ids):
    """Validate a test file has proper BEHAVIOR_IDs"""
    try:
        content = filepath.read_text(encoding='utf-8')
        
        # Check if file has any test functions
        test_functions = re.findall(r'def (test_\w+)', content)
        if not test_functions:
            return True, "No test functions found"
        
        # Check for BEHAVIOR_IDs
        behavior_ids = re.findall(r'BEHAVIOR_ID:\s*(\w+_\d+)', content)
        
        if not behavior_ids:
            return False, f"[!] VIOLATION: {len(test_functions)} test functions but 0 BEHAVIOR_IDs"
        
        # Check if all BEHAVIOR_IDs exist in registry
        invalid_ids = [bid for bid in behavior_ids if bid not in existing_ids]
        if invalid_ids:
            return False, f"[!] VIOLATION: Unknown BEHAVIOR_IDs: {invalid_ids}"
        
        # Check for duplicates within file
        if len(behavior_ids) != len(set(behavior_ids)):
            duplicates = [bid for bid in behavior_ids if behavior_ids.count(bid) > 1]
            return False, f"[!] VIOLATION: Duplicate BEHAVIOR_IDs in file: {set(duplicates)}"
        
        return True, f"[+] OK: {len(test_functions)} tests, {len(behavior_ids)} BEHAVIOR_IDs"
        
    except Exception as e:
        return False, f"[!] ERROR: {e}"

def enforce_gate(test_dirs=None):
    """Enforce BEHAVIOR_ID gate on all test files"""
    if test_dirs is None:
        test_dirs = ['tests/unit', 'tests/integration', 'tests/architecture', 'tests/contract', 'tests/resilience']
    
    print("=" * 80)
    print("BEHAVIOR_ID GATE VALIDATION")
    print("=" * 80)
    
    # Load registry
    existing_ids = load_registry()
    print(f"\nRegistry contains: {len(existing_ids)} behavior IDs")
    
    # Scan all test files
    violations = []
    valid_files = []
    
    for test_dir in test_dirs:
        dir_path = BASE_PATH / test_dir
        if dir_path.exists():
            for filepath in dir_path.rglob('test_*.py'):
                rel_path = str(filepath.relative_to(BASE_PATH))
                is_valid, message = validate_test_file(filepath, existing_ids)
                
                if is_valid:
                    valid_files.append((rel_path, message))
                else:
                    violations.append((rel_path, message))
    
    # Report results
    print(f"\n{'=' * 80}")
    print("VALIDATION RESULTS")
    print(f"{'=' * 80}")
    
    print(f"\n[+] Valid files: {len(valid_files)}")
    print(f"[-] Violations: {len(violations)}")
    
    if violations:
        print(f"\n{'=' * 80}")
        print("VIOLATIONS (MUST BE FIXED)")
        print(f"{'=' * 80}")
        
        for filepath, message in sorted(violations):
            print(f"\n{filepath}")
            print(f"  {message}")
    
    # Summary by violation type
    no_id_violations = [v for v in violations if "0 BEHAVIOR_IDs" in v[1]]
    unknown_id_violations = [v for v in violations if "Unknown BEHAVIOR_IDs" in v[1]]
    duplicate_violations = [v for v in violations if "Duplicate BEHAVIOR_IDs" in v[1]]
    
    print(f"\n{'=' * 80}")
    print("VIOLATION SUMMARY")
    print(f"{'=' * 80}")
    print(f"Files without BEHAVIOR_IDs: {len(no_id_violations)}")
    print(f"Files with unknown BEHAVIOR_IDs: {len(unknown_id_violations)}")
    print(f"Files with duplicate BEHAVIOR_IDs: {len(duplicate_violations)}")
    
    # Exit code based on violations
    if violations:
        print(f"\n[!] GATE FAILED: {len(violations)} violations found")
        print("Fix violations before proceeding")
        return False
    else:
        print(f"\n[+] GATE PASSED: All files compliant")
        return True

if __name__ == "__main__":
    enforce_gate()

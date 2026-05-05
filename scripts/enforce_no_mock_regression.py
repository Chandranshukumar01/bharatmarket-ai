import os
import sys
import re
from pathlib import Path

# Paths to scan
TARGET_DIRS = [
    "tests/unit/domain",
    "tests/unit/core",
]

FORBIDDEN_PATTERNS = [
    (re.compile(r'\bMagicMock\b'), "MagicMock (Use deterministic fakes instead)"),
    (re.compile(r'\bAsyncMock\b'), "AsyncMock (Use deterministic fakes instead)"),
    (re.compile(r'\.assert_called_once\('), "assert_called_once (Assert state/outcome, not interaction)"),
    (re.compile(r'\.assert_called_with\('), "assert_called_with (Assert state/outcome, not interaction)"),
    (re.compile(r'\.assert_any_call\('), "assert_any_call (Assert state/outcome, not interaction)"),
    (re.compile(r'\.call_count\b'), "call_count (Assert state/outcome, not interaction)"),
]

def scan_file(file_path: Path) -> list:
    violations = []
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
            
        for line_num, line in enumerate(lines, 1):
            # Skip comments
            if line.strip().startswith('#'):
                continue
                
            for pattern, reason in FORBIDDEN_PATTERNS:
                if pattern.search(line):
                    violations.append(f"  Line {line_num}: {reason}")
    except Exception as e:
        print(f"Error reading {file_path}: {e}")
    
    return violations

def run_guard():
    print("--- PHASE 6: Mock Regression Guard ---")
    print("Enforcing Domain & Core behavior-first testing rules...\n")
    
    total_violations = 0
    scanned_files = 0
    
    for dir_path in TARGET_DIRS:
        base_path = Path(dir_path)
        if not base_path.exists():
            continue
            
        for file_path in base_path.rglob("test_*.py"):
            scanned_files += 1
            violations = scan_file(file_path)
            
            if violations:
                print(f"[FAIL] {file_path}")
                for v in violations:
                    print(v)
                total_violations += len(violations)
                
    print(f"\nSummary: Scanned {scanned_files} files.")
    
    if total_violations > 0:
        print(f"[FAILED] Found {total_violations} mock-illusion regression(s).")
        print("Fix: Replace Mocks with Behavior/Fakes. Assert state, not interaction.")
        sys.exit(1)
    else:
        print("[SUCCESS] No mock regressions found in Core/Domain layers.")
        sys.exit(0)

if __name__ == "__main__":
    run_guard()

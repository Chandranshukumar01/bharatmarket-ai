"""Parametrize Candidate Finder — Phase 5 Engine.

Identifies groups of fragmented tests that should be merged via @pytest.mark.parametrize.
Tests are clustered if they share a common prefix (indicating they test the same behavior concept)
AND have either all success-path assertions or all exception-path assertions.
"""

import ast
import json
import re
from collections import defaultdict
from pathlib import Path

SCAN_ROOT = Path("tests/unit")

# Helper to find common prefixes (e.g. test_validate_gst_valid -> test_validate_gst)
def get_base_name(name: str) -> str:
    # Strip common suffixes that indicate test variants
    patterns = [
        r'_success$', r'_failure$', r'_valid$', r'_invalid$', r'_error$',
        r'_raises$', r'_missing.*$', r'_empty.*$', r'_null.*$', r'_with_.*$',
        r'_when_.*$', r'_if_.*$', r'_on_.*$'
    ]
    base = name
    for p in patterns:
        base = re.sub(p, '', base)
    
    # If no standard suffix, try to find numeric or simple trailing words
    if base == name:
        parts = name.split('_')
        if len(parts) > 3: # test_foo_bar_1
            return '_'.join(parts[:-1])
    return base

def is_exception_test(node: ast.FunctionDef) -> bool:
    """Returns True if the test checks for an exception (e.g. pytest.raises)."""
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            func = n.func
            if isinstance(func, ast.Attribute) and func.attr == "raises":
                return True
    return False

def scan_file(file_path: Path) -> list:
    try:
        source = file_path.read_text(encoding="utf-8")
        tree = ast.parse(source)
    except Exception:
        return []

    tests = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("test_"):
                tests.append({
                    "name": node.name,
                    "lineno": node.lineno,
                    "is_exception": is_exception_test(node)
                })

    # Group by base name and exception type
    clusters = defaultdict(list)
    for t in tests:
        base = get_base_name(t["name"])
        key = f"{base} [{'Exception' if t['is_exception'] else 'Success'}]"
        clusters[key].append(t)

    # Return clusters with >1 test
    valid_clusters = []
    for key, funcs in clusters.items():
        if len(funcs) > 1:
            valid_clusters.append({
                "cluster_group": key,
                "tests": funcs
            })
            
    return valid_clusters

def main():
    test_files = sorted(SCAN_ROOT.rglob("test_*.py"))
    all_clusters = {}
    
    for f in test_files:
        clusters = scan_file(f)
        if clusters:
            all_clusters[str(f)] = clusters

    # Output human readable
    total_tests = 0
    total_clusters = 0
    
    with open("parametrize_candidates.txt", "w", encoding="utf-8") as out:
        for f, clusters in all_clusters.items():
            out.write(f"\n{'='*60}\n{f}\n{'='*60}\n")
            for c in clusters:
                total_clusters += 1
                total_tests += len(c['tests'])
                out.write(f"\n  Cluster: {c['cluster_group']}\n")
                for t in c['tests']:
                    out.write(f"    - {t['name']} (L{t['lineno']})\n")
                    
    print(f"Found {total_clusters} parametrization clusters involving {total_tests} tests.")
    print("Details saved to parametrize_candidates.txt")

if __name__ == "__main__":
    main()

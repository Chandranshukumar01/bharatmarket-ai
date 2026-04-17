"""AST-Based Cross-File Duplicate Test Detector — Phase 4 Engine.

Production-grade tool for detecting identical test functions across DIFFERENT files
using structural AST comparison + semantic assertion/call/fixture matching.

Usage:
    py -3.12 scripts/ast_cross_file_detector.py tests/unit

Output: JSON report to stdout + human-readable summary to stderr.
"""

import ast
import hashlib
import json
import sys
from pathlib import Path
from collections import defaultdict
from typing import Any

# ---------- CONFIG ----------
TEST_PREFIX = "test_"
SCAN_ROOT = Path("tests/unit")

# ---------- HELPERS ----------

def normalize_ast(node: ast.AST) -> ast.AST:
    """Remove non-semantic attributes like line numbers and column offsets."""
    for child in ast.walk(node):
        for attr in ("lineno", "col_offset", "end_lineno", "end_col_offset", "type_comment"):
            if hasattr(child, attr):
                setattr(child, attr, None)
    return node

def ast_to_string(node: ast.AST) -> str:
    """Stable AST dump for hashing — ignores positional attributes."""
    return ast.dump(node, annotate_fields=True, include_attributes=False)

def hash_node(node: ast.AST) -> str:
    """MD5 hash of normalized AST structure."""
    return hashlib.md5(ast_to_string(node).encode()).hexdigest()

def hash_nodes(nodes: list) -> str:
    """Hash a list of AST nodes as a synthetic module body."""
    if not nodes:
        return "empty"
    wrapper = ast.Module(body=nodes, type_ignores=[])
    return hash_node(normalize_ast(wrapper))

# ---------- EXTRACTION ----------

class TestAnalyzer(ast.NodeVisitor):
    def __init__(self, file_path: str):
        self.tests: list[dict[str, Any]] = []
        self._current_class: str | None = None
        self.file_path = file_path

    def visit_ClassDef(self, node: ast.ClassDef):
        old_class = self._current_class
        self._current_class = node.name
        self.generic_visit(node)
        self._current_class = old_class

    def visit_FunctionDef(self, node: ast.FunctionDef):
        if node.name.startswith(TEST_PREFIX):
            self.tests.append({
                "file": self.file_path,
                "name": node.name,
                "class": self._current_class,
                "lineno": node.lineno,
                "end_lineno": node.end_lineno,
                "node": node,
                "asserts": self._extract_asserts(node),
                "calls": self._extract_calls(node),
                "fixtures": self._extract_fixtures(node),
            })
        self.generic_visit(node)

    visit_AsyncFunctionDef = visit_FunctionDef

    def _extract_asserts(self, node: ast.AST) -> list[ast.AST]:
        asserts = []
        for n in ast.walk(node):
            if isinstance(n, ast.Assert):
                asserts.append(n)
            elif isinstance(n, ast.Call):
                func = n.func
                if isinstance(func, ast.Attribute) and func.attr == "raises":
                    asserts.append(n)
        return asserts

    def _extract_calls(self, node: ast.AST) -> list[str]:
        calls = []
        for n in ast.walk(node):
            if isinstance(n, ast.Call):
                if isinstance(n.func, ast.Name):
                    calls.append(n.func.id)
                elif isinstance(n.func, ast.Attribute):
                    calls.append(n.func.attr)
        return sorted(set(calls))

    def _extract_fixtures(self, node: ast.FunctionDef) -> list[str]:
        return [arg.arg for arg in node.args.args if arg.arg not in ("self", "cls")]

# ---------- SIGNATURE BUILDING ----------

def build_signature(test: dict) -> tuple:
    normalized = normalize_ast(test["node"])
    body_hash = hash_node(normalized)
    assert_hash = hash_nodes(test["asserts"])
    calls = tuple(sorted(test["calls"]))
    fixtures = tuple(sorted(test["fixtures"]))
    return (body_hash, assert_hash, calls, fixtures)

# ---------- SAFETY FILTER ----------

def is_safe_duplicate(group: list[dict]) -> bool:
    # Rule 1: All tests must call the same functions
    call_sets = set(tuple(t["calls"]) for t in group)
    if len(call_sets) > 1: return False
    # Rule 2: All tests must have structurally identical assertions
    assert_hashes = set(hash_nodes(t["asserts"]) for t in group)
    if len(assert_hashes) > 1: return False
    # Rule 3: All tests must use the same fixtures
    fixture_sets = set(tuple(sorted(t["fixtures"])) for t in group)
    if len(fixture_sets) > 1: return False
    # Rule 4: Must have at least 1 assertion
    if all(len(t["asserts"]) == 0 for t in group): return False
    return True

# ---------- SUITE SCANNER ----------

def scan_directory(root: Path) -> dict:
    test_files = sorted(root.rglob("test_*.py"))
    all_tests = []
    errors = []

    for file_path in test_files:
        try:
            source = file_path.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(file_path))
            analyzer = TestAnalyzer(str(file_path))
            analyzer.visit(tree)
            all_tests.extend(analyzer.tests)
        except Exception as e:
            errors.append({"file": str(file_path), "error": str(e)})

    # Group globally by signature
    groups = defaultdict(list)
    for test in all_tests:
        sig = build_signature(test)
        groups[sig].append(test)

    # Filter to only groups that span MULTIPLE DIFFERENT files
    cross_file_clusters = []
    for sig, tests in groups.items():
        files_in_group = set(t["file"] for t in tests)
        if len(files_in_group) > 1 and is_safe_duplicate(tests):
            # Format cluster output
            cluster_info = {
                "tests": [
                    {
                        "file": t["file"],
                        "name": t["name"],
                        "class": t["class"],
                        "line": t["lineno"],
                        "assertions": len(t["asserts"])
                    } for t in tests
                ],
                "signature": {
                    "body_hash": sig[0][:8],
                    "assert_hash": sig[1][:8],
                    "calls": list(sig[2])[:5],
                    "fixtures": list(sig[3])
                }
            }
            cross_file_clusters.append(cluster_info)

    return {
        "total_files": len(test_files),
        "total_tests_scanned": len(all_tests),
        "cross_file_clusters": len(cross_file_clusters),
        "errors": errors,
        "clusters": cross_file_clusters
    }

# ---------- REPORTING ----------

def print_summary(results: dict, out=sys.stderr):
    print(f"\n{'='*60}", file=out)
    print(f"  AST CROSS-FILE DUPLICATE DETECTION — PHASE 4", file=out)
    print(f"{'='*60}", file=out)
    print(f"  Files scanned:         {results['total_files']}", file=out)
    print(f"  Total tests:           {results['total_tests_scanned']}", file=out)
    print(f"  Cross-file clusters:   {results['cross_file_clusters']}", file=out)
    if results['errors']:
        print(f"  ⚠️ Parse errors:        {len(results['errors'])}", file=out)
    print(f"{'='*60}\n", file=out)

    for i, cluster in enumerate(results["clusters"], 1):
        print(f"  Cluster {i}:", file=out)
        for t in cluster["tests"]:
            print(f"    - {t['file']} :: {t['name']} (L{t['line']})", file=out)
        print(f"      Calls: {cluster['signature']['calls']}", file=out)
        print(file=out)

# ---------- MAIN ----------

def main():
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else SCAN_ROOT
    results = scan_directory(target)
    print_summary(results)
    print(json.dumps(results, indent=2))

if __name__ == "__main__":
    main()

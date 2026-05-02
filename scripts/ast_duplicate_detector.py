"""AST-Based Same-File Duplicate Test Detector — Phase 3 Engine.

Production-grade tool for detecting identical test functions within the same file
using structural AST comparison + semantic assertion/call/fixture matching.

Usage:
    py -3.12 scripts/ast_duplicate_detector.py                    # Scan all unit tests
    py -3.12 scripts/ast_duplicate_detector.py tests/unit/domain  # Scan specific directory
    py -3.12 scripts/ast_duplicate_detector.py tests/unit/domain/test_circuit_breaker.py  # Single file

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
        for attr in (
            "lineno",
            "col_offset",
            "end_lineno",
            "end_col_offset",
            "type_comment",
        ):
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
    """Extract test function metadata from a parsed AST."""

    def __init__(self):
        self.tests: list[dict[str, Any]] = []
        self._current_class: str | None = None

    def visit_ClassDef(self, node: ast.ClassDef):
        old_class = self._current_class
        self._current_class = node.name
        self.generic_visit(node)
        self._current_class = old_class

    def visit_FunctionDef(self, node: ast.FunctionDef):
        if node.name.startswith(TEST_PREFIX):
            self.tests.append(
                {
                    "name": node.name,
                    "class": self._current_class,
                    "lineno": node.lineno,
                    "end_lineno": node.end_lineno,
                    "node": node,
                    "asserts": self._extract_asserts(node),
                    "calls": self._extract_calls(node),
                    "fixtures": self._extract_fixtures(node),
                    "decorators": self._extract_decorators(node),
                    "body_lines": (node.end_lineno or node.lineno) - node.lineno + 1,
                }
            )
        self.generic_visit(node)

    visit_AsyncFunctionDef = visit_FunctionDef  # Handle async test functions

    def _extract_asserts(self, node: ast.AST) -> list[ast.AST]:
        """Extract assert statements and pytest.raises calls."""
        asserts = []
        for n in ast.walk(node):
            if isinstance(n, ast.Assert):
                asserts.append(n)
            elif isinstance(n, ast.Call):
                # Catch pytest.raises(...)
                func = n.func
                if isinstance(func, ast.Attribute) and func.attr == "raises":
                    asserts.append(n)
        return asserts

    def _extract_calls(self, node: ast.AST) -> list[str]:
        """Extract all function/method call names."""
        calls = []
        for n in ast.walk(node):
            if isinstance(n, ast.Call):
                if isinstance(n.func, ast.Name):
                    calls.append(n.func.id)
                elif isinstance(n.func, ast.Attribute):
                    calls.append(n.func.attr)
        return sorted(set(calls))

    def _extract_fixtures(self, node: ast.FunctionDef) -> list[str]:
        """Extract fixture parameters (excluding 'self')."""
        return [arg.arg for arg in node.args.args if arg.arg not in ("self", "cls")]

    def _extract_decorators(self, node: ast.FunctionDef) -> list[str]:
        """Extract decorator names for context."""
        decorators = []
        for dec in node.decorator_list:
            if isinstance(dec, ast.Name):
                decorators.append(dec.id)
            elif isinstance(dec, ast.Attribute):
                decorators.append(
                    f"{ast_to_string(dec.value)}.{dec.attr}"
                    if hasattr(dec, "value")
                    else dec.attr
                )
            elif isinstance(dec, ast.Call):
                if isinstance(dec.func, ast.Name):
                    decorators.append(dec.func.id)
                elif isinstance(dec.func, ast.Attribute):
                    decorators.append(dec.func.attr)
        return decorators


# ---------- SIGNATURE BUILDING ----------


def build_signature(test: dict) -> tuple:
    """Build a structural + semantic signature for duplicate detection.

    Two tests are duplicates iff ALL of these match:
    1. Body hash (full AST structure minus line numbers)
    2. Assertion hash (assertion semantics)
    3. Call graph (functions invoked)
    4. Fixtures used
    """
    normalized = normalize_ast(test["node"])
    body_hash = hash_node(normalized)
    assert_hash = hash_nodes(test["asserts"])
    calls = tuple(sorted(test["calls"]))
    fixtures = tuple(sorted(test["fixtures"]))

    return (body_hash, assert_hash, calls, fixtures)


# ---------- SAFETY FILTER ----------


def is_safe_duplicate(group: list[dict]) -> bool:
    """Final safety gate before marking a group as deletable.

    Returns False if any semantic divergence is detected.
    """
    # Rule 1: All tests must call the same functions
    call_sets = set(tuple(t["calls"]) for t in group)
    if len(call_sets) > 1:
        return False

    # Rule 2: All tests must have structurally identical assertions
    assert_hashes = set(hash_nodes(t["asserts"]) for t in group)
    if len(assert_hashes) > 1:
        return False

    # Rule 3: All tests must use the same fixtures
    fixture_sets = set(tuple(sorted(t["fixtures"])) for t in group)
    if len(fixture_sets) > 1:
        return False

    # Rule 4: Must have at least 1 assertion (skip trivial empty tests)
    if all(len(t["asserts"]) == 0 for t in group):
        return False

    return True


# ---------- BEST TEST SELECTION ----------


def pick_best_test(tests: list[dict]) -> dict:
    """Select the best test to keep from a duplicate group.

    Selection criteria (in priority order):
    1. Most assertions (higher signal density)
    2. Most function calls (broader coverage)
    3. Has docstring
    4. Shorter name (cleaner naming)
    """

    def score(t):
        has_docstring = (
            (
                isinstance(t["node"].body[0], ast.Expr)
                and isinstance(t["node"].body[0].value, (ast.Constant, ast.Str))
            )
            if t["node"].body
            else False
        )
        return (
            -len(t["asserts"]),  # more assertions = better
            -len(t["calls"]),  # more coverage = better
            not has_docstring,  # has docstring = better
            len(t["name"]),  # shorter name = better
        )

    return sorted(tests, key=score)[0]


# ---------- FILE SCANNER ----------


def find_duplicates_in_file(file_path: Path) -> dict:
    """Scan a single file for same-file duplicate tests.

    Returns a dict with file path, duplicate clusters, and keep/delete recommendations.
    """
    try:
        source = file_path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(file_path))
    except (SyntaxError, UnicodeDecodeError) as e:
        return {
            "file": str(file_path),
            "error": str(e),
            "clusters": [],
            "total_tests": 0,
            "total_clusters": 0,
            "total_deletable": 0,
        }

    analyzer = TestAnalyzer()
    analyzer.visit(tree)

    # Group by signature
    groups = defaultdict(list)
    for test in analyzer.tests:
        sig = build_signature(test)
        groups[sig].append(test)

    # Filter to actual duplicates (group size > 1) that pass safety
    clusters = []
    for sig, tests in groups.items():
        if len(tests) > 1 and is_safe_duplicate(tests):
            best = pick_best_test(tests)
            clusters.append(
                {
                    "keep": {
                        "name": best["name"],
                        "class": best["class"],
                        "line": best["lineno"],
                        "assertions": len(best["asserts"]),
                    },
                    "delete": [
                        {
                            "name": t["name"],
                            "class": t["class"],
                            "line": t["lineno"],
                            "end_line": t["end_lineno"],
                            "assertions": len(t["asserts"]),
                        }
                        for t in tests
                        if t["name"] != best["name"]
                    ],
                    "signature": {
                        "body_hash": sig[0][:8],
                        "assert_hash": sig[1][:8],
                        "calls": list(sig[2])[:5],  # Truncate for readability
                        "fixtures": list(sig[3]),
                    },
                }
            )

    return {
        "file": str(file_path),
        "total_tests": len(analyzer.tests),
        "total_clusters": len(clusters),
        "total_deletable": sum(len(c["delete"]) for c in clusters),
        "clusters": clusters,
    }


# ---------- SUITE SCANNER ----------


def scan_directory(root: Path) -> list[dict]:
    """Scan all test files in a directory tree."""
    results = []
    test_files = sorted(root.rglob("test_*.py"))

    for file_path in test_files:
        result = find_duplicates_in_file(file_path)
        if result["total_clusters"] > 0 or result.get("error"):
            results.append(result)

    return results


# ---------- REPORTING ----------


def print_summary(results: list[dict], out=sys.stderr):
    """Print human-readable summary."""
    total_files_scanned = len(list(SCAN_ROOT.rglob("test_*.py")))
    files_with_dupes = len([r for r in results if r["total_clusters"] > 0])
    total_clusters = sum(r["total_clusters"] for r in results)
    total_deletable = sum(r["total_deletable"] for r in results)
    errors = [r for r in results if r.get("error")]

    print(f"\n{'='*60}", file=out)
    print("  AST DUPLICATE DETECTION — PHASE 3 REPORT", file=out)
    print(f"{'='*60}", file=out)
    print(f"  Files scanned:      {total_files_scanned}", file=out)
    print(f"  Files with dupes:   {files_with_dupes}", file=out)
    print(f"  Duplicate clusters: {total_clusters}", file=out)
    print(f"  Tests deletable:    {total_deletable}", file=out)
    if errors:
        print(f"  ⚠️  Parse errors:    {len(errors)}", file=out)
    print(f"{'='*60}\n", file=out)

    for result in results:
        if result.get("error"):
            print(f"  ❌ {result['file']}: {result['error']}", file=out)
            continue

        if result["total_clusters"] == 0:
            continue

        print(
            f"  📄 {result['file']} ({result['total_tests']} tests, {result['total_deletable']} deletable)",
            file=out,
        )

        for i, cluster in enumerate(result["clusters"], 1):
            keep = cluster["keep"]
            print(f"     Cluster {i}:", file=out)
            print(
                f"       ✅ KEEP:   {keep['name']} (L{keep['line']}, {keep['assertions']} asserts)",
                file=out,
            )
            for d in cluster["delete"]:
                print(
                    f"       ❌ DELETE: {d['name']} (L{d['line']}-{d['end_line']}, {d['assertions']} asserts)",
                    file=out,
                )
            print(f"       Calls: {cluster['signature']['calls']}", file=out)
        print(file=out)


# ---------- MAIN ----------


def main():
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else SCAN_ROOT

    if target.is_file():
        results = [find_duplicates_in_file(target)]
    elif target.is_dir():
        results = scan_directory(target)
    else:
        print(f"Error: {target} not found", file=sys.stderr)
        sys.exit(1)

    # Human-readable summary to stderr
    print_summary(results)

    # Machine-readable JSON to stdout
    json_output = {
        "scan_target": str(target),
        "total_files_with_duplicates": len(
            [r for r in results if r["total_clusters"] > 0]
        ),
        "total_clusters": sum(r["total_clusters"] for r in results),
        "total_deletable_tests": sum(r["total_deletable"] for r in results),
        "files": results,
    }
    print(json.dumps(json_output, indent=2))


if __name__ == "__main__":
    main()

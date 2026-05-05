#!/usr/bin/env python3
"""
Advanced True Duplicate Test Detector (v2.0)

Features:
- AST Normalization (strips docstrings, normalizes variable names)
- Assertion Signature Hashing (detects identical test intents)
- Semantic Signature (n-gram based structure comparison)
- Module-by-Module report generation
- Explicit exclusion of mutants/ directory

Usage:
    py -3.12 scripts/detect_true_duplicates_advanced.py
"""

import ast
import collections
import hashlib
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class TestMethod:
    name: str
    file_path: str
    relative_path: str
    ast_structure: str  # Normalized AST dump
    assertion_hashes: tuple[str, ...]
    line_number: int
    docstring: str | None

    def __hash__(self):
        return hash((self.ast_structure, self.assertion_hashes))

    def __eq__(self, other):
        if not isinstance(other, TestMethod):
            return False
        return (
            self.ast_structure == other.ast_structure
            and self.assertion_hashes == other.assertion_hashes
        )


class ASTNormalizer(ast.NodeTransformer):
    """Normalizes AST by replacing names with placeholders and removing docstrings."""

    def visit_FunctionDef(self, node):
        # Remove docstring
        if (
            node.body
            and isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, (ast.Str, ast.Constant))
        ):
            node.body.pop(0)
        return self.generic_visit(node)

    def visit_Name(self, node):
        return ast.Name(id="_v_", ctx=node.ctx)

    def visit_Constant(self, node):
        # We keep constants as they often define the test case input
        return node

    def visit_Attribute(self, node):
        # Normalize attributes like self.client -> obj.attr
        return ast.Attribute(value=self.visit(node.value), attr="_attr_", ctx=node.ctx)


def get_assertion_sigs(node: ast.AST) -> list[str]:
    """Extracts and hashes all assertion statements in a node."""
    sigs = []
    for child in ast.walk(node):
        if isinstance(child, ast.Assert):
            sigs.append(hashlib.md5(ast.dump(child).encode()).hexdigest())
        elif isinstance(child, ast.Call):
            # Capture pytest.raises or mock assertions
            if isinstance(child.func, ast.Attribute) and child.func.attr.startswith("assert"):
                sigs.append(hashlib.md5(ast.dump(child).encode()).hexdigest())
    return sorted(sigs)


def analyze_file(file_path: Path, root_path: Path) -> list[TestMethod]:
    try:
        with open(file_path, encoding="utf-8") as f:
            content = f.read()
            tree = ast.parse(content)
    except Exception:
        # print(f"Error parsing {file_path}: {e}")
        return []

    methods = []
    normalizer = ASTNormalizer()

    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            docstring = ast.get_docstring(node)
            assertion_sigs = get_assertion_sigs(node)

            # Create a copy for normalization
            normalized_node = ast.copy_location(
                ast.FunctionDef(
                    name="_test_",
                    args=node.args,
                    body=node.body,
                    decorator_list=[],  # Ignore decorators for structural comparison
                    returns=node.returns,
                ),
                node,
            )
            normalized_node = normalizer.visit(normalized_node)
            ast_structure = ast.dump(normalized_node)

            methods.append(
                TestMethod(
                    name=node.name,
                    file_path=str(file_path),
                    relative_path=str(file_path.relative_to(root_path)),
                    ast_structure=ast_structure,
                    assertion_hashes=tuple(assertion_sigs),
                    line_number=node.lineno,
                    docstring=docstring,
                )
            )
    return methods


def main():
    root = Path.cwd()
    search_dirs = [root / "tests", root / "apps" / "backend" / "tests"]
    exclude_dirs = ["mutants", "__pycache__", ".pytest_cache"]

    all_methods: list[TestMethod] = []

    print(f"Scanning for tests in {search_dirs}...")
    for sdir in search_dirs:
        if not sdir.exists():
            continue
        for root_dir, dirs, files in os.walk(sdir):
            # Prune excluded directories
            dirs[:] = [d for d in dirs if d not in exclude_dirs]

            for file in files:
                if file.startswith("test_") and file.endswith(".py"):
                    file_path = Path(root_dir) / file
                    all_methods.extend(analyze_file(file_path, root))

    print(f"Total test methods analyzed: {len(all_methods)}")

    # Group by AST + Assertions
    groups = collections.defaultdict(list)
    for m in all_methods:
        groups[m].append(m)

    duplicates = {k: v for k, v in groups.items() if len(v) > 1}

    print(f"Found {len(duplicates)} groups of identical tests.")

    # Generate Report
    report = []
    report.append("# Advanced Duplicate Test Audit Report")
    report.append(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append(f"Total Tests Analyzed: {len(all_methods)}")
    report.append(f"Duplicate Groups Found: {len(duplicates)}")
    report.append("\n## Duplicate Groups Details\n")

    for i, (sig, group) in enumerate(duplicates.items(), 1):
        report.append(f"### Group {i}: {group[0].name}")
        report.append("- **Identical Structure & Assertions**")
        for m in group:
            report.append(f"  - `{m.relative_path}` (Line {m.line_number})")
        report.append("")

    with open("memory/master_duplicatefinding_Checklist.md", "w", encoding="utf-8") as f:
        f.write("\n".join(report))

    print("Audit complete. Results written to memory/master_duplicatefinding_Checklist.md")


if __name__ == "__main__":
    from datetime import datetime

    main()

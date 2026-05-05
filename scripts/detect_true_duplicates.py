#!/usr/bin/env python3
"""
Detect TRUE Duplicate Tests (Not Intentional Overlaps)

This script finds tests that are ACTUALLY duplicated (same input, same assertion, 
same intent) vs tests that just happen to cover the same code (intentional pyramid).

Usage:
    python scripts/detect_true_duplicates.py
    
Output:
    - Lists potential true duplicates
    - Suggests which to consolidate
    - Flags intentional overlaps to keep
"""

import ast
import hashlib
from pathlib import Path
from dataclasses import dataclass
from typing import List, Dict, Set, Tuple


@dataclass
class TestSignature:
    """Fingerprint of a test for comparison."""
    name: str
    file_path: str
    function_hash: str  # AST hash (structure)
    assertion_hash: str  # Hash of assertions only
    imports: Tuple[str, ...]
    
    def is_likely_duplicate_of(self, other: 'TestSignature') -> bool:
        """Determine if two tests are TRUE duplicates."""
        # Same name + similar structure = potential duplicate
        name_match = self.name == other.name
        
        # Same assertions = definitely testing same thing
        assertion_match = self.assertion_hash == other.assertion_hash
        
        # Same structure = same setup/teardown/flow
        structure_match = self.function_hash == other.function_hash
        
        # TRUE duplicate requires:
        # - Same name AND same assertions (copy-paste)
        # - OR same structure AND same assertions (identical logic)
        return (name_match and assertion_match) or (structure_match and assertion_match)


def get_assertion_hash(node: ast.FunctionDef) -> str:
    """Extract and hash just the assertions from a test function."""
    assertions = []
    
    for child in ast.walk(node):
        if isinstance(child, ast.Assert):
            # Normalize the assertion to string
            try:
                assertion_str = ast.dump(child)
                assertions.append(assertion_str)
            except:
                pass
        elif isinstance(child, ast.Call):
            # Check for pytest assertions (assert_* methods)
            if isinstance(child.func, ast.Attribute):
                if child.func.attr.startswith('assert'):
                    try:
                        assertion_str = ast.dump(child)
                        assertions.append(assertion_str)
                    except:
                        pass
    
    # Create hash of sorted assertions
    assertions_str = '\n'.join(sorted(assertions))
    return hashlib.md5(assertions_str.encode()).hexdigest()[:12]


def get_function_structure_hash(node: ast.FunctionDef) -> str:
    """Hash the structure of a function (without variable names)."""
    # Create a normalized version of the AST
    # Remove variable names, keep structure
    
    class StructureNormalizer(ast.NodeTransformer):
        def visit_Name(self, node):
            # Replace all names with generic placeholders
            return ast.Name(id='_var_', ctx=node.ctx)
        
        def visit_Constant(self, node):
            # Keep constants (they matter for test data)
            return node
    
    try:
        normalized = StructureNormalizer().visit(node)
        normalized_str = ast.dump(normalized)
        return hashlib.md5(normalized_str.encode()).hexdigest()[:12]
    except:
        return "error"


def extract_tests_from_file(file_path: Path) -> List[TestSignature]:
    """Extract all test functions from a Python file."""
    tests = []
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            tree = ast.parse(f.read())
    except Exception as e:
        print(f"  Warning: Could not parse {file_path}: {e}")
        return tests
    
    # Get imports for context
    imports = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            imports.append(module)
    
    # Extract test functions
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            if node.name.startswith('test_'):
                sig = TestSignature(
                    name=node.name,
                    file_path=str(file_path),
                    function_hash=get_function_structure_hash(node),
                    assertion_hash=get_assertion_hash(node),
                    imports=tuple(sorted(set(imports)))
                )
                tests.append(sig)
    
    return tests


def find_duplicates(tests: List[TestSignature]) -> Dict[str, List[TestSignature]]:
    """Group tests by potential duplication."""
    
    # Create groups by name
    by_name: Dict[str, List[TestSignature]] = {}
    for test in tests:
        if test.name not in by_name:
            by_name[test.name] = []
        by_name[test.name].append(test)
    
    # Find groups with multiple files (potential duplicates)
    duplicates = {}
    for name, group in by_name.items():
        if len(group) > 1:
            # Check if they're actually duplicates
            unique_assertions = set(t.assertion_hash for t in group)
            if len(unique_assertions) == 1:
                # Same assertions = likely true duplicate
                duplicates[name] = group
    
    return duplicates


def main():
    print("=" * 70)
    print("TRUE DUPLICATE TEST DETECTOR")
    print("=" * 70)
    print()
    
    # Collect all tests
    all_tests: List[TestSignature] = []
    
    print("Scanning tests/ directory...")
    for file_path in Path('tests').rglob('test_*.py'):
        if '__pycache__' in str(file_path):
            continue
        tests = extract_tests_from_file(file_path)
        all_tests.extend(tests)
        print(f"  {file_path}: {len(tests)} tests")
    
    print()
    print("Scanning mutants/tests/ directory...")
    for file_path in Path('mutants/tests').rglob('test_*.py'):
        if '__pycache__' in str(file_path):
            continue
        tests = extract_tests_from_file(file_path)
        all_tests.extend(tests)
        print(f"  {file_path}: {len(tests)} tests")
    
    print()
    print("=" * 70)
    print(f"TOTAL TESTS FOUND: {len(all_tests)}")
    print("=" * 70)
    print()
    
    # Find duplicates
    duplicates = find_duplicates(all_tests)
    
    if not duplicates:
        print("✅ NO TRUE DUPLICATES FOUND")
        print()
        print("Your test overlap is INTENTIONAL (test pyramid), not wasteful.")
        print("Same functions tested in different layers = good design.")
        return
    
    print("⚠️  POTENTIAL TRUE DUPLICATES FOUND")
    print("=" * 70)
    print()
    
    for test_name, group in sorted(duplicates.items()):
        print(f"Test: {test_name}")
        print(f"  Found {len(group)} instances with IDENTICAL assertions:")
        
        for test in group:
            rel_path = test.file_path.replace('\\', '/')
            print(f"    - {rel_path}")
        
        print()
        print("  🔍 RECOMMENDATION:")
        
        # Analyze if consolidation is safe
        paths = [t.file_path for t in group]
        has_unit = any('/unit/' in p for p in paths)
        has_integration = any('/integration/' in p for p in paths)
        has_mutation = any('/mutants/' in p for p in paths)
        
        if has_unit and has_integration and not has_mutation:
            print("    These serve different purposes (unit vs integration).")
            print("    → KEEP BOTH (different test layers)")
        elif has_unit and has_mutation:
            print("    Unit test and mutation test - different intents.")
            print("    → KEEP BOTH (mutation adds boundary coverage)")
        elif len(set(t.file_path for t in group)) == 1:
            print("    Same file - TRUE DUPLICATE!")
            print("    → DELETE one (identical tests in same file)")
        else:
            print("    Same assertions, different files.")
            print("    → REVIEW: Check if test purposes differ")
        
        print()
    
    print("=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"Tests with same name: {len(duplicates)}")
    print()
    print("Remember:")
    print("  ✅ KEEP if: Different layers (unit/integration/mutation)")
    print("  ✅ KEEP if: Different boundary conditions")
    print("  ❌ DELETE if: Same file, same assertions, same purpose")
    print()
    print("Intentional overlap is GOOD - it's test pyramid robustness.")


if __name__ == '__main__':
    main()

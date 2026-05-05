#!/usr/bin/env python3
"""
TEST DUPLICATE DETECTOR - BharatMarket AI Test Governance

Detects semantically duplicate tests across the entire test suite.
Prevents "AI Test Factory Syndrome" - where agents generate redundant tests.

Usage:
    python scripts/test_governance/duplicate_detector.py --check
    python scripts/test_governance/duplicate_detector.py --scan
    python scripts/test_governance/duplicate_detector.py --report

Exit codes:
    0 = No duplicates found
    1 = Duplicates detected (CI failure)
    2 = Configuration error
"""

import ast
import json
import hashlib
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Set, Tuple, Optional
import argparse


@dataclass
class TestBehavior:
    """Represents a single test behavior extracted from test code."""
    function_name: str
    class_name: Optional[str]
    file_path: str
    behavior_id: Optional[str]
    behavior_description: Optional[str]
    target_function: Optional[str]  # Function being tested
    assertions: List[str]  # Normalized assertion patterns
    setup_patterns: List[str]  # Fixtures, mocks used
    semantic_hash: str  # Fingerprint for duplicate detection
    line_number: int
    
    def to_dict(self) -> dict:
        return asdict(self)


class TestParser:
    """Parses Python test files to extract behavior signatures."""
    
    BEHAVIOR_ID_PATTERN = re.compile(r'BEHAVIOR_ID:\s*(\w+_\d+)', re.IGNORECASE)
    BEHAVIOR_DESC_PATTERN = re.compile(r'BEHAVIOR:\s*(.+?)(?:\n|$)', re.IGNORECASE)
    
    def __init__(self, tests_dir: Path):
        self.tests_dir = tests_dir
        
    def parse_all_tests(self) -> List[TestBehavior]:
        """Parse all test files and extract behaviors."""
        behaviors = []
        test_files = list(self.tests_dir.rglob("test_*.py"))
        
        print(f"🔍 Scanning {len(test_files)} test files...")
        
        for test_file in test_files:
            if "__pycache__" in str(test_file):
                continue
            try:
                behaviors.extend(self._parse_file(test_file))
            except SyntaxError as e:
                print(f"⚠️  Syntax error in {test_file}: {e}")
                continue
                
        print(f"✅ Found {len(behaviors)} test functions")
        return behaviors
    
    def _parse_file(self, file_path: Path) -> List[TestBehavior]:
        """Parse a single test file."""
        behaviors = []
        content = file_path.read_text(encoding='utf-8')
        tree = ast.parse(content)
        
        class_name = None
        
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                class_name = node.name
                # Parse test methods in class
                for item in node.body:
                    if isinstance(item, ast.FunctionDef) and item.name.startswith('test_'):
                        behavior = self._extract_behavior(
                            item, file_path, class_name, content
                        )
                        behaviors.append(behavior)
                        
            elif isinstance(node, ast.FunctionDef) and node.name.startswith('test_'):
                # Standalone test function
                # Only process if not already processed as part of a class
                if not self._is_method_of_class(node, tree):
                    behavior = self._extract_behavior(node, file_path, None, content)
                    behaviors.append(behavior)
                    
        return behaviors
    
    def _is_method_of_class(self, func: ast.FunctionDef, tree: ast.AST) -> bool:
        """Check if function is a method inside a class."""
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                for item in node.body:
                    if item is func:
                        return True
        return False
    
    def _extract_behavior(self, func: ast.FunctionDef, file_path: Path, 
                          class_name: Optional[str], content: str) -> TestBehavior:
        """Extract behavior information from a test function."""
        # Get docstring
        docstring = ast.get_docstring(func) or ""
        
        # Extract behavior ID
        behavior_id_match = self.BEHAVIOR_ID_PATTERN.search(docstring)
        behavior_id = behavior_id_match.group(1) if behavior_id_match else None
        
        # Extract behavior description
        behavior_desc_match = self.BEHAVIOR_DESC_PATTERN.search(docstring)
        behavior_desc = behavior_desc_match.group(1).strip() if behavior_desc_match else None
        
        # Extract assertions
        assertions = self._extract_assertions(func)
        
        # Extract setup patterns (fixtures, mocks)
        setup_patterns = self._extract_setup_patterns(func)
        
        # Determine target function being tested
        target_function = self._extract_target_function(func, docstring)
        
        # Generate semantic hash for duplicate detection
        semantic_hash = self._generate_semantic_hash(assertions, setup_patterns, target_function)
        
        return TestBehavior(
            function_name=func.name,
            class_name=class_name,
            file_path=str(file_path.relative_to(self.tests_dir.parent)),
            behavior_id=behavior_id,
            behavior_description=behavior_desc,
            target_function=target_function,
            assertions=assertions,
            setup_patterns=setup_patterns,
            semantic_hash=semantic_hash,
            line_number=func.lineno
        )
    
    def _extract_assertions(self, func: ast.FunctionDef) -> List[str]:
        """Extract and normalize assertion patterns from function."""
        assertions = []
        
        for node in ast.walk(func):
            if isinstance(node, ast.Assert):
                # Convert assertion to normalized string
                assertion_str = ast.unparse(node) if hasattr(ast, 'unparse') else "assert"
                # Normalize: remove specific values, keep structure
                normalized = self._normalize_assertion(assertion_str)
                assertions.append(normalized)
                
            elif isinstance(node, ast.Call):
                # Check for pytest assert methods (assertEqual, assertTrue, etc.)
                if isinstance(node.func, ast.Attribute):
                    method_name = node.func.attr
                    if method_name.startswith('assert'):
                        normalized = f"assert.{method_name}()"
                        assertions.append(normalized)
                        
        return assertions
    
    def _normalize_assertion(self, assertion: str) -> str:
        """Normalize assertion by removing specific values."""
        # Replace string literals with <STR>
        assertion = re.sub(r'"[^"]*"', '<STR>', assertion)
        assertion = re.sub(r"'[^']*'", '<STR>', assertion)
        # Replace numbers with <NUM>
        assertion = re.sub(r'\b\d+\b', '<NUM>', assertion)
        # Replace variable names with <VAR> (simplified)
        return assertion
    
    def _extract_setup_patterns(self, func: ast.FunctionDef) -> List[str]:
        """Extract setup patterns like fixtures and mocks."""
        patterns = []
        
        for node in ast.walk(func):
            if isinstance(node, ast.Call):
                # Detect mock.patch, MagicMock, etc.
                if isinstance(node.func, ast.Attribute):
                    if 'mock' in node.func.attr.lower():
                        patterns.append(f"mock.{node.func.attr}")
                elif isinstance(node.func, ast.Name):
                    if node.func.id in ['patch', 'Mock', 'MagicMock', 'AsyncMock']:
                        patterns.append(node.func.id)
                        
        return patterns
    
    def _extract_target_function(self, func: ast.FunctionDef, docstring: str) -> Optional[str]:
        """Determine which function is being tested."""
        # Try to extract from docstring patterns like "Tests X.y.z"
        patterns = [
            r'Tests?\s+(\w+(?:\.\w+)*)',
            r'BEHAVIOR:\s*(\w+)/(\w+)',
        ]
        for pattern in patterns:
            match = re.search(pattern, docstring, re.IGNORECASE)
            if match:
                return match.group(1)
                
        # Try to infer from function name
        # e.g., test_calculate_budget -> calculate_budget
        name = func.name
        if name.startswith('test_'):
            return name[5:]
            
        return None
    
    def _generate_semantic_hash(self, assertions: List[str], 
                                 setup_patterns: List[str],
                                 target: Optional[str]) -> str:
        """Generate a hash representing the semantic structure of the test."""
        # Combine key elements that define test semantics
        hash_content = "|".join([
            target or "unknown",
            ",".join(sorted(assertions)),
            ",".join(sorted(setup_patterns))
        ])
        return hashlib.md5(hash_content.encode()).hexdigest()[:12]


class DuplicateDetector:
    """Detects duplicate tests based on semantic analysis."""
    
    def __init__(self, behaviors: List[TestBehavior]):
        self.behaviors = behaviors
        self.duplicates: Dict[str, List[TestBehavior]] = defaultdict(list)
        
    def detect_duplicates(self) -> Dict[str, List[TestBehavior]]:
        """Detect duplicate tests using multiple strategies."""
        # Strategy 1: Exact semantic hash match
        self._detect_by_semantic_hash()
        
        # Strategy 2: Same behavior ID (should be unique)
        self._detect_by_behavior_id()
        
        # Strategy 3: Same target + similar assertions
        self._detect_by_target_and_assertions()
        
        return dict(self.duplicates)
    
    def _detect_by_semantic_hash(self):
        """Group tests by semantic hash."""
        hash_groups: Dict[str, List[TestBehavior]] = defaultdict(list)
        
        for behavior in self.behaviors:
            hash_groups[behavior.semantic_hash].append(behavior)
            
        for hash_val, group in hash_groups.items():
            if len(group) > 1:
                key = f"SEMANTIC_HASH_{hash_val}"
                self.duplicates[key].extend(group)
    
    def _detect_by_behavior_id(self):
        """Detect tests with duplicate behavior IDs."""
        id_groups: Dict[str, List[TestBehavior]] = defaultdict(list)
        
        for behavior in self.behaviors:
            if behavior.behavior_id:
                id_groups[behavior.behavior_id].append(behavior)
                
        for behavior_id, group in id_groups.items():
            if len(group) > 1:
                key = f"DUPLICATE_BEHAVIOR_ID_{behavior_id}"
                self.duplicates[key] = group
    
    def _detect_by_target_and_assertions(self):
        """Detect tests testing same target with similar assertions."""
        target_groups: Dict[str, List[TestBehavior]] = defaultdict(list)
        
        for behavior in self.behaviors:
            if behavior.target_function:
                key = f"{behavior.target_function}:{','.join(sorted(behavior.assertions))}"
                target_groups[key].append(behavior)
                
        for key, group in target_groups.items():
            if len(group) > 1:
                dup_key = f"SIMILAR_ASSERTIONS_{hashlib.md5(key.encode()).hexdigest()[:8]}"
                self.duplicates[dup_key].extend(group)


class BehaviorRegistrySync:
    """Syncs detected behaviors with the behavior registry."""
    
    def __init__(self, registry_path: Path):
        self.registry_path = registry_path
        self.registry = self._load_registry()
        
    def _load_registry(self) -> dict:
        """Load the behavior registry."""
        if self.registry_path.exists():
            return json.loads(self.registry_path.read_text())
        return {"behaviors": {}, "orphaned_tests": [], "duplicates_detected": []}
    
    def sync_behaviors(self, behaviors: List[TestBehavior]) -> Tuple[int, int, int]:
        """Sync behaviors and return (mapped, orphaned, duplicates)."""
        registry_ids = set(self.registry.get("behaviors", {}).keys())
        detected_ids = {b.behavior_id for b in behaviors if b.behavior_id}
        
        # Find orphaned tests (in registry but not detected)
        orphaned = registry_ids - detected_ids
        
        # Find unmapped tests (detected but not in registry)
        unmapped = detected_ids - registry_ids
        
        # Update registry
        self.registry["orphaned_tests"] = list(orphaned)
        
        # Update coverage stats
        total = len(behaviors)
        mapped = len([b for b in behaviors if b.behavior_id and b.behavior_id in registry_ids])
        
        self.registry["behavior_coverage"] = {
            "total_behaviors_defined": len(registry_ids),
            "total_tests_found": total,
            "behaviors_mapped": mapped,
            "coverage_percentage": round((mapped / total) * 100, 2) if total > 0 else 0,
            "unmapped_behaviors": list(unmapped),
            "orphaned_behaviors": list(orphaned)
        }
        
        self._save_registry()
        
        return mapped, len(orphaned), len(unmapped)
    
    def update_duplicates(self, duplicates: Dict[str, List[TestBehavior]]):
        """Update registry with detected duplicates."""
        dup_list = []
        for dup_type, tests in duplicates.items():
            dup_list.append({
                "type": dup_type,
                "count": len(tests),
                "tests": [{"file": t.file_path, "function": t.function_name, 
                          "behavior_id": t.behavior_id} for t in tests]
            })
        
        self.registry["duplicates_detected"] = dup_list
        self._save_registry()
    
    def _save_registry(self):
        """Save the updated registry."""
        self.registry_path.write_text(json.dumps(self.registry, indent=2))


def main():
    parser = argparse.ArgumentParser(description="Test Duplicate Detector")
    parser.add_argument("--check", action="store_true", 
                       help="Check for duplicates (CI mode - exits non-zero if found)")
    parser.add_argument("--scan", action="store_true",
                       help="Scan and report all behaviors")
    parser.add_argument("--report", action="store_true",
                       help="Generate detailed report")
    parser.add_argument("--tests-dir", type=Path, 
                       default=Path("e:/MBA CSE project/bharatmarket-ai/tests"),
                       help="Path to tests directory")
    parser.add_argument("--registry", type=Path,
                       default=Path("e:/MBA CSE project/bharatmarket-ai/memory/test/BEHAVIOR_REGISTRY.json"),
                       help="Path to behavior registry")
    
    args = parser.parse_args()
    
    # Parse all tests
    parser_obj = TestParser(args.tests_dir)
    behaviors = parser_obj.parse_all_tests()
    
    # Detect duplicates
    detector = DuplicateDetector(behaviors)
    duplicates = detector.detect_duplicates()
    
    # Sync with registry
    registry_sync = BehaviorRegistrySync(args.registry)
    mapped, orphaned, unmapped = registry_sync.sync_behaviors(behaviors)
    registry_sync.update_duplicates(duplicates)
    
    # Print summary
    print("\n" + "="*60)
    print("📊 TEST GOVERNANCE REPORT")
    print("="*60)
    print(f"Total tests scanned:     {len(behaviors)}")
    print(f"Behaviors mapped:        {mapped}")
    print(f"Orphaned in registry:    {orphaned}")
    print(f"Unmapped (need IDs):     {unmapped}")
    print(f"Duplicate groups found:  {len(duplicates)}")
    
    if duplicates:
        print("\n🚨 DUPLICATE TESTS DETECTED:")
        for dup_type, tests in duplicates.items():
            print(f"\n  {dup_type}:")
            for test in tests[:5]:  # Show first 5
                print(f"    - {test.file_path}::{test.function_name}")
            if len(tests) > 5:
                print(f"    ... and {len(tests) - 5} more")
    
    print("\n" + "="*60)
    
    # Exit codes for CI
    if args.check and duplicates:
        print("❌ FAIL: Duplicates detected")
        sys.exit(1)
    elif args.check:
        print("✅ PASS: No duplicates detected")
        sys.exit(0)
    
    if args.report:
        # Generate detailed JSON report
        report_path = Path("test_duplicate_report.json")
        report = {
            "total_tests": len(behaviors),
            "mapped": mapped,
            "orphaned": orphaned,
            "unmapped": unmapped,
            "duplicates": {k: [t.to_dict() for t in v] for k, v in duplicates.items()}
        }
        report_path.write_text(json.dumps(report, indent=2))
        print(f"📄 Detailed report saved to: {report_path}")


if __name__ == "__main__":
    main()

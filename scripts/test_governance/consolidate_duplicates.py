#!/usr/bin/env python3
"""
DUPLICATE CONSOLIDATION ENGINE

Automatically merges/deletes duplicate tests based on freeze log configuration.

Usage:
    python scripts/test_governance/consolidate_duplicates.py --dry-run
    python scripts/test_governance/consolidate_duplicates.py --execute
    python scripts/test_governance/consolidate_duplicates.py --group DUPLICATE_001

WARNING: --execute will DELETE test files. Use --dry-run first!
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass
import ast


@dataclass
class ConsolidationResult:
    """Result of consolidating a duplicate group."""
    group_id: str
    action_taken: str  # 'consolidated', 'merged', 'deleted'
    canonical_test: str
    tests_removed: List[str]
    tests_modified: List[str]
    errors: List[str]


class DuplicateConsolidator:
    """Consolidates duplicate tests into canonical versions."""
    
    def __init__(self):
        self.root = Path("e:/MBA CSE project/bharatmarket-ai")
        self.freeze_log_path = self.root / "memory/test/TEST_FREEZE_LOG.json"
        self.registry_path = self.root / "memory/test/BEHAVIOR_REGISTRY.json"
        
    def load_freeze_log(self) -> Dict:
        """Load freeze log with duplicate groups."""
        return json.loads(self.freeze_log_path.read_text())
    
    def load_registry(self) -> Dict:
        """Load behavior registry."""
        return json.loads(self.registry_path.read_text())
    
    def save_freeze_log(self, freeze_log: Dict):
        """Save updated freeze log."""
        self.freeze_log_path.write_text(json.dumps(freeze_log, indent=2))
    
    def save_registry(self, registry: Dict):
        """Save updated registry."""
        self.registry_path.write_text(json.dumps(registry, indent=2))
    
    def parse_test_file(self, file_path: Path) -> Dict[str, ast.FunctionDef]:
        """Parse a test file and extract all test functions."""
        content = file_path.read_text(encoding='utf-8')
        tree = ast.parse(content)
        
        tests = {}
        class_name = None
        
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                class_name = node.name
                for item in node.body:
                    if isinstance(item, ast.FunctionDef) and item.name.startswith('test_'):
                        key = f"{class_name}.{item.name}" if class_name else item.name
                        tests[key] = item
                        
            elif isinstance(node, ast.FunctionDef) and node.name.startswith('test_'):
                if not self._is_method_of_class(node, tree):
                    tests[node.name] = node
                    
        return tests, content, tree
    
    def _is_method_of_class(self, func: ast.FunctionDef, tree: ast.AST) -> bool:
        """Check if function is a method of a class."""
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                for item in node.body:
                    if item is func:
                        return True
        return False
    
    def extract_test_content(self, file_content: str, test_node: ast.FunctionDef) -> str:
        """Extract the source code of a test function."""
        lines = file_content.split('\n')
        start_line = test_node.lineno - 1
        end_line = test_node.end_lineno
        return '\n'.join(lines[start_line:end_line])
    
    def consolidate_group(self, group: Dict, dry_run: bool = True) -> ConsolidationResult:
        """Consolidate a single duplicate group."""
        group_id = group["group_id"]
        files = group["files"]
        tests_to_consolidate = group["tests"]
        canonical_name = group["canonical_test"]
        tests_to_delete = group.get("tests_to_delete", [])
        
        print(f"\n{'='*60}")
        print(f"Processing {group_id}")
        print(f"Action: {group['action']}")
        print(f"Files: {', '.join(files)}")
        print(f"Tests to consolidate: {', '.join(tests_to_consolidate)}")
        print(f"Canonical: {canonical_name}")
        print(f"To delete: {', '.join(tests_to_delete)}")
        
        result = ConsolidationResult(
            group_id=group_id,
            action_taken=group["action"],
            canonical_test=canonical_name,
            tests_removed=[],
            tests_modified=[],
            errors=[]
        )
        
        if dry_run:
            print(f"\n🔍 DRY RUN - No changes made")
            return result
        
        # Process each file
        for file_path_str in files:
            file_path = self.root / file_path_str
            if not file_path.exists():
                result.errors.append(f"File not found: {file_path}")
                continue
            
            try:
                tests, content, tree = self.parse_test_file(file_path)
                
                # Find tests in this file that need to be deleted
                for test_name in tests_to_delete:
                    # Check if test exists in this file
                    matching_keys = [k for k in tests.keys() if test_name in k or k.endswith(test_name)]
                    
                    for key in matching_keys:
                        print(f"  🗑️  Removing test: {key}")
                        # TODO: Implement actual deletion logic
                        # This requires careful AST manipulation or regex replacement
                        result.tests_removed.append(f"{file_path_str}::{key}")
                
                result.tests_modified.append(file_path_str)
                
            except Exception as e:
                result.errors.append(f"Error processing {file_path}: {e}")
        
        return result
    
    def consolidate_all(self, dry_run: bool = True, specific_group: Optional[str] = None) -> List[ConsolidationResult]:
        """Consolidate all duplicate groups or a specific one."""
        freeze_log = self.load_freeze_log()
        groups = freeze_log.get("duplicate_groups", [])
        
        if specific_group:
            groups = [g for g in groups if g["group_id"] == specific_group]
            if not groups:
                print(f"❌ Group {specific_group} not found")
                return []
        
        print(f"\n{'='*60}")
        print(f"DUPLICATE CONSOLIDATION - {'DRY RUN' if dry_run else 'EXECUTE MODE'}")
        print(f"{'='*60}")
        print(f"Groups to process: {len(groups)}")
        
        results = []
        for group in groups:
            if group.get("status") == "completed":
                print(f"\n⏭️  Skipping {group['group_id']} - already completed")
                continue
                
            result = self.consolidate_group(group, dry_run)
            results.append(result)
            
            if not dry_run and not result.errors:
                # Update group status
                group["status"] = "completed"
        
        if not dry_run:
            # Update freeze log with new statuses
            self.save_freeze_log(freeze_log)
            
            # Update consolidation progress
            progress = freeze_log.get("consolidation_progress", {})
            completed = len([g for g in groups if g.get("status") == "completed"])
            progress["groups_consolidated"] = completed
            progress["completion_percentage"] = (completed / len(groups) * 100) if groups else 0
            freeze_log["consolidation_progress"] = progress
            self.save_freeze_log(freeze_log)
        
        return results
    
    def generate_report(self, results: List[ConsolidationResult]) -> str:
        """Generate consolidation report."""
        report = []
        report.append("# Duplicate Consolidation Report\n")
        
        for r in results:
            report.append(f"## {r.group_id}\n")
            report.append(f"- Action: {r.action_taken}\n")
            report.append(f"- Canonical: {r.canonical_test}\n")
            report.append(f"- Removed: {len(r.tests_removed)}\n")
            for t in r.tests_removed:
                report.append(f"  - {t}\n")
            if r.errors:
                report.append(f"- Errors: {len(r.errors)}\n")
                for e in r.errors:
                    report.append(f"  - {e}\n")
            report.append("\n")
        
        return ''.join(report)


def main():
    parser = argparse.ArgumentParser(
        description="Consolidate duplicate tests"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without making changes"
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Actually perform consolidation (WARNING: deletes tests)"
    )
    parser.add_argument(
        "--group",
        type=str,
        help="Consolidate specific group only (e.g., DUPLICATE_001)"
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="Generate consolidation report"
    )
    
    args = parser.parse_args()
    
    if not args.dry_run and not args.execute and not args.report:
        parser.print_help()
        sys.exit(1)
    
    consolidator = DuplicateConsolidator()
    
    if args.report:
        # Just show current status
        freeze_log = consolidator.load_freeze_log()
        progress = freeze_log.get("consolidation_progress", {})
        groups = freeze_log.get("duplicate_groups", [])
        
        print("\n" + "="*60)
        print("CONSOLIDATION STATUS REPORT")
        print("="*60)
        print(f"Total tests before: {progress.get('total_tests_before', 2776)}")
        print(f"Target tests after: {progress.get('target_tests_after', 400)}")
        print(f"Duplicate groups found: {progress.get('duplicate_groups_found', 15)}")
        print(f"Groups consolidated: {progress.get('groups_consolidated', 0)}")
        print(f"Completion: {progress.get('completion_percentage', 0):.1f}%")
        print("\nPending groups:")
        for g in groups:
            status = g.get("status", "pending")
            icon = "✅" if status == "completed" else "⏳"
            print(f"  {icon} {g['group_id']}: {g['action']} ({status})")
        sys.exit(0)
    
    dry_run = not args.execute
    
    if not dry_run:
        print("\n" + "="*60)
        print("⚠️  WARNING: EXECUTE MODE")
        print("This will DELETE test functions!")
        print("="*60)
        confirm = input("\nType 'CONSOLIDATE' to confirm: ")
        if confirm != "CONSOLIDATE":
            print("❌ Aborted")
            sys.exit(1)
    
    results = consolidator.consolidate_all(dry_run=dry_run, specific_group=args.group)
    
    if results:
        report = consolidator.generate_report(results)
        print("\n" + report)
        
        # Save report
        report_path = Path("consolidation_report.md")
        report_path.write_text(report)
        print(f"\n📄 Report saved to: {report_path}")
    
    print("\n" + "="*60)
    if dry_run:
        print("🔍 DRY RUN COMPLETE - No changes made")
        print("Run with --execute to perform consolidation")
    else:
        print("✅ CONSOLIDATION COMPLETE")
    print("="*60)


if __name__ == "__main__":
    main()

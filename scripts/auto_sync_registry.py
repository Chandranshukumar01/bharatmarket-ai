#!/usr/bin/env python3
"""
Auto-Sync Registry Generator - Step 1 of 4
======================================

ELIMINATES REGISTRY DRIFT FOREVER

Parses actual test files → extracts real classes/methods → auto-generates registry
No manual mappings. No fake entries. No drift.

Usage:
    python scripts/auto_sync_registry.py --dry-run    # Preview changes
    python scripts/auto_sync_registry.py --apply      # Update registry
    python scripts/auto_sync_registry.py --verify     # Check for drift

Execution Order (non-negotiable):
1. Auto-Sync Registry (THIS FILE) - eliminate drift
2. Existence Validator - enforce truth
3. Mutation Testing Setup - measure effectiveness  
4. Continuous Truth Engine - automate all layers
"""

import ast
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime
import argparse


@dataclass
class TestEntry:
    """A single test extracted from code."""
    id: str
    domain: str
    test_file: str
    class_name: str
    method_name: str
    behavior_id: str
    description: str
    validated: bool = True
    last_synced: str = None
    
    def __post_init__(self):
        if self.last_synced is None:
            self.last_synced = datetime.now().isoformat()


class TestExtractor(ast.NodeVisitor):
    """AST visitor to extract test classes and methods from Python files."""
    
    def __init__(self, filepath: str, domain_hint: str = None):
        self.filepath = filepath
        self.test_classes: List[Tuple[str, List[str]]] = []  # (class_name, [methods])
        self.domain_hint = domain_hint
        
    def visit_ClassDef(self, node: ast.ClassDef):
        """Extract test classes (classes starting with 'Test')."""
        if node.name.startswith('Test'):
            methods = []
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name.startswith('test_'):
                    methods.append(item.name)
            if methods:  # Only include classes with test methods
                self.test_classes.append((node.name, methods))
        self.generic_visit(node)


def extract_domain_from_path(filepath: str) -> str:
    """Infer domain from file path."""
    path_parts = Path(filepath).parts
    
    # Map path patterns to domains
    domain_patterns = {
        'validators': 'validators',
        'auth': 'auth',
        'campaign': 'campaign',
        'critic': 'campaign',
        'privacy': 'privacy',
        'analytics': 'analytics',
        'prediction': 'prediction',
        'optimization': 'optimization',
        'segmentation': 'segmentation',
        'attribution': 'attribution',
        'budget': 'budget',
        'competitive': 'competitive',
        'ab_testing': 'ab_testing',
        'quality_judge': 'quality_judge',
        'conversion_tracker': 'conversion_tracker',
        'auto_optimizer': 'auto_optimizer',
        'drift_monitor': 'drift_monitor',
        'evaluation': 'evaluation',
        'performance_monitor': 'performance_monitor',
        'lineage_tracker': 'lineage_tracker',
        'data_protection': 'privacy',
        'data_rights': 'privacy',
        'breach_notification': 'privacy',
        'consent_manager': 'privacy',
        'llm': 'ai',
        'timegpt': 'prediction',
        'market_calibration': 'prediction',
        'orchestrator': 'prediction',
        'auth_security': 'privacy',
        'data_principal_rights': 'privacy',
    }
    
    # Check each part of the path
    for part in path_parts:
        for pattern, domain in domain_patterns.items():
            if pattern in part.lower():
                return domain
    
    # Default domains based on directory
    if 'unit' in path_parts:
        return 'general'
    if 'integration' in path_parts:
        return 'integration'
    if 'e2e' in path_parts:
        return 'e2e'
    if 'chaos' in path_parts:
        return 'chaos'
    
    return 'uncategorized'


def generate_test_id(domain: str, index: int, is_unit: bool = True) -> str:
    """Generate consistent test IDs."""
    prefix = 'TEST'
    domain_code = domain.upper()[:4]
    test_type = 'UNIT' if is_unit else 'INT'
    return f"{prefix}_{domain_code}_{test_type}_{index:03d}"


def generate_behavior_id(domain: str, method_name: str) -> str:
    """Generate behavior ID from method name."""
    # Convert test_validate_city_returns_normalized → VALIDATE_CITY_RETURNS_NORMALIZED
    behavior = method_name.replace('test_', '').upper()
    return f"BEHAVIOR_{extract_domain_from_path(domain).upper()}_{behavior}"


def parse_test_file(filepath: str) -> List[TestEntry]:
    """Parse a test file and extract all test entries."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            tree = ast.parse(f.read())
    except SyntaxError as e:
        print(f"  [ERROR] Syntax error in {filepath}: {e}")
        return []
    except Exception as e:
        print(f"  [ERROR] Error parsing {filepath}: {e}")
        return []
    
    extractor = TestExtractor(filepath)
    extractor.visit(tree)
    
    domain = extract_domain_from_path(filepath)
    entries = []
    
    for class_index, (class_name, methods) in enumerate(extractor.test_classes):
        for method_index, method_name in enumerate(methods):
            # Generate unique ID
            test_index = class_index * 100 + method_index
            test_id = generate_test_id(domain, test_index)
            
            # Generate behavior ID
            behavior_id = generate_behavior_id(domain, method_name)
            
            # Generate description
            description = method_name.replace('test_', '').replace('_', ' ').title()
            
            entry = TestEntry(
                id=test_id,
                domain=domain,
                test_file=filepath,
                class_name=class_name,
                method_name=method_name,
                behavior_id=behavior_id,
                description=description,
                validated=True,
                last_synced=datetime.now().isoformat()
            )
            entries.append(entry)
    
    return entries


def scan_test_directory(test_dir: str = 'tests') -> Dict[str, List[TestEntry]]:
    """Scan all test files and extract entries organized by domain."""
    all_entries: Dict[str, List[TestEntry]] = {}
    
    test_path = Path(test_dir)
    if not test_path.exists():
        print(f"❌ Test directory not found: {test_dir}")
        return all_entries
    
    print(f"\n[SCAN] Scanning {test_dir}/ for test files...")
    
    # Find all test_*.py files
    test_files = list(test_path.rglob('test_*.py'))
    print(f"   Found {len(test_files)} test files")
    
    for test_file in test_files:
        # Skip __pycache__ and conftest
        if '__pycache__' in str(test_file) or test_file.name == 'conftest.py':
            continue
            
        print(f"   Parsing: {test_file}")
        entries = parse_test_file(str(test_file))
        
        for entry in entries:
            if entry.domain not in all_entries:
                all_entries[entry.domain] = []
            all_entries[entry.domain].append(entry)
    
    return all_entries


def generate_registry_structure(entries_by_domain: Dict[str, List[TestEntry]]) -> Dict:
    """Generate the new registry structure."""
    registry = {
        "schema_version": "3.0-auto",
        "generated_at": datetime.now().isoformat(),
        "source": "auto_sync_registry.py - AST extraction",
        "total_tests": sum(len(entries) for entries in entries_by_domain.values()),
        "domains": {}
    }
    
    for domain, entries in sorted(entries_by_domain.items()):
        # Create domain entry
        domain_data = {
            "test_count": len(entries),
            "test_file": entries[0].test_file if entries else None,
            "confidence": "HIGH" if all(e.validated for e in entries) else "MEDIUM",
            "last_synced": datetime.now().isoformat(),
            "tests": []
        }
        
        for entry in entries:
            test_data = {
                "id": entry.id,
                "function": f"{entry.class_name}.{entry.method_name}",
                "test_file": entry.test_file,
                "description": entry.description,
                "behavior_id": entry.behavior_id,
                "validated": entry.validated,
                "last_synced": entry.last_synced
            }
            domain_data["tests"].append(test_data)
        
        registry["domains"][domain] = domain_data
    
    return registry


def compare_with_existing(new_registry: Dict, existing_path: str) -> Dict:
    """Compare new registry with existing to show drift."""
    try:
        with open(existing_path, 'r') as f:
            existing = json.load(f)
    except FileNotFoundError:
        return {"status": "NEW", "changes": [], "drift_detected": False}
    
    changes = []
    
    # Compare total counts
    existing_total = existing.get('total_tests', 0)
    new_total = new_registry['total_tests']
    
    if existing_total != new_total:
        changes.append({
            "type": "COUNT_MISMATCH",
            "old": existing_total,
            "new": new_total,
            "diff": new_total - existing_total
        })
    
    # Check for missing/extra tests
    existing_tests = set()
    for domain, data in existing.get('domains', {}).items():
        for test in data.get('tests', []):
            existing_tests.add((test.get('id'), test.get('function')))
    
    new_tests = set()
    for domain, data in new_registry['domains'].items():
        for test in data['tests']:
            new_tests.add((test['id'], test['function']))
    
    missing = existing_tests - new_tests
    extra = new_tests - existing_tests
    
    if missing:
        changes.append({
            "type": "TESTS_REMOVED",
            "count": len(missing),
            "examples": list(missing)[:5]
        })
    
    if extra:
        changes.append({
            "type": "TESTS_ADDED",
            "count": len(extra),
            "examples": list(extra)[:5]
        })
    
    return {
        "status": "DRIFT_DETECTED" if changes else "SYNC",
        "changes": changes,
        "drift_detected": bool(changes)
    }


def apply_registry_update(new_registry: Dict, output_path: str, backup: bool = True):
    """Apply the new registry, optionally backing up the old one."""
    output_file = Path(output_path)
    
    # Backup existing
    if backup and output_file.exists():
        backup_path = output_file.with_suffix('.json.backup')
        with open(output_file, 'r') as f:
            old_data = f.read()
        with open(backup_path, 'w') as f:
            f.write(old_data)
        print(f"   [BACKUP] Created: {backup_path}")
    
    # Write new registry
    with open(output_file, 'w') as f:
        json.dump(new_registry, f, indent=2)
    
    print(f"   [DONE] Registry updated: {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description='Auto-Sync Registry Generator - Eliminates drift forever'
    )
    parser.add_argument('--dry-run', action='store_true',
                        help='Preview changes without applying')
    parser.add_argument('--apply', action='store_true',
                        help='Apply registry updates')
    parser.add_argument('--verify', action='store_true',
                        help='Check for drift only')
    parser.add_argument('--output', default='memory/registry/tests/unit_auto.json',
                        help='Output registry file path')
    parser.add_argument('--existing', default='memory/registry/tests/unit.json',
                        help='Existing registry to compare against')
    
    args = parser.parse_args()
    
    print("=" * 70)
    print("AUTO-SYNC REGISTRY GENERATOR - Step 1 of 4")
    print("=" * 70)
    print("\nGoal: Code -> Tests -> Registry (auto-generated only)")
    print("Eliminates: Manual mappings, fake entries, drift")
    print()
    
    # Step 1: Scan test files
    entries_by_domain = scan_test_directory('tests')
    
    if not entries_by_domain:
        print("[ERROR] No test files found")
        sys.exit(1)
    
    total_tests = sum(len(entries) for entries in entries_by_domain.values())
    print(f"\n[INFO] Extracted {total_tests} tests across {len(entries_by_domain)} domains")
    
    # Step 2: Generate new registry
    new_registry = generate_registry_structure(entries_by_domain)
    
    # Step 3: Compare with existing
    print(f"\n[COMPARE] With existing registry: {args.existing}")
    comparison = compare_with_existing(new_registry, args.existing)
    
    if comparison['drift_detected']:
        print(f"   [WARNING] DRIFT DETECTED:")
        for change in comparison['changes']:
            print(f"      - {change['type']}: {change}")
    else:
        print(f"   [OK] No drift detected")
    
    # Step 4: Output results
    if args.dry_run:
        print(f"\n[DRY RUN] Preview of new registry:")
        print(json.dumps(new_registry, indent=2)[:2000])
        print(f"\n   ... (truncated)")
        print(f"\n   [OUTPUT] Would write to: {args.output}")
        
    elif args.apply:
        print(f"\n[APPLY] Updating registry...")
        apply_registry_update(new_registry, args.output)
        print(f"\n[DONE] Step 1 COMPLETE: Registry auto-synced")
        print(f"   Total tests: {new_registry['total_tests']}")
        print(f"   Domains: {list(new_registry['domains'].keys())}")
        print(f"\nNext: Run Step 2 - Existence Validator")
        
    elif args.verify:
        print(f"\n[VERIFY] Complete")
        if comparison['drift_detected']:
            print(f"   [WARNING] Drift detected - run with --apply to fix")
            sys.exit(1)
        else:
            print(f"   [OK] Registry is in sync")
            
    else:
        parser.print_help()
        print(f"\n[HINT] Use --dry-run to preview, --apply to update, --verify to check")


if __name__ == '__main__':
    main()

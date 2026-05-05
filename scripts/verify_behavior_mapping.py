#!/usr/bin/env python3
"""
Verify behavior mapping integrity and generate final report
"""

import os
import re
import json
from pathlib import Path
from datetime import datetime

BASE_PATH = Path('e:/MBA CSE project/bharatmarket-ai')
REGISTRY_PATH = BASE_PATH / 'memory/test/BEHAVIOR_REGISTRY.json'

def main():
    print("=" * 70)
    print("BEHAVIOR MAPPING VERIFICATION")
    print("=" * 70)
    
    # Load registry
    with open(REGISTRY_PATH, 'r', encoding='utf-8') as f:
        registry = json.load(f)
    
    behaviors = registry.get('behaviors', {})
    coverage = registry.get('behavior_coverage', {})
    
    print(f"\nRegistry Statistics:")
    print(f"  Total behaviors: {len(behaviors)}")
    print(f"  Coverage: {coverage.get('coverage_percentage', 0)}%")
    print(f"  Target: {coverage.get('target_percentage', 0)}%")
    
    # Count by prefix
    prefix_counts = {}
    for behavior in behaviors.values():
        bid = behavior.get('behavior_id', 'UNKNOWN')
        prefix = bid.split('_')[0] if '_' in bid else 'NO_PREFIX'
        prefix_counts[prefix] = prefix_counts.get(prefix, 0) + 1
    
    print(f"\nBehaviors by Prefix:")
    for prefix, count in sorted(prefix_counts.items(), key=lambda x: -x[1]):
        print(f"  {prefix}: {count}")
    
    # Check for duplicate behavior IDs
    all_ids = [b.get('behavior_id') for b in behaviors.values()]
    duplicates = {bid: all_ids.count(bid) for bid in all_ids if all_ids.count(bid) > 1}
    
    if duplicates:
        print(f"\n⚠️ Duplicate Behavior IDs Found:")
        for bid, count in duplicates.items():
            print(f"  {bid}: appears {count} times")
    else:
        print(f"\n✅ No duplicate Behavior IDs")
    
    # Check for missing fields
    required_fields = ['behavior_id', 'description', 'test_file', 'test_function', 'domain']
    incomplete = []
    for key, behavior in behaviors.items():
        missing = [f for f in required_fields if not behavior.get(f)]
        if missing:
            incomplete.append((key, missing))
    
    if incomplete:
        print(f"\n⚠️ Behaviors with missing fields:")
        for key, missing in incomplete[:10]:
            print(f"  {key}: missing {missing}")
        if len(incomplete) > 10:
            print(f"  ... and {len(incomplete) - 10} more")
    else:
        print(f"\n✅ All behaviors have required fields")
    
    # Sample behaviors by category
    print(f"\nSample Behaviors:")
    categories = {}
    for behavior in behaviors.values():
        domain = behavior.get('domain', 'unknown')
        if domain not in categories:
            categories[domain] = []
        categories[domain].append(behavior)
    
    for domain, items in sorted(categories.items())[:5]:
        print(f"\n  {domain} ({len(items)} behaviors):")
        for item in items[:3]:
            print(f"    - {item.get('behavior_id')}: {item.get('description', 'N/A')[:50]}...")
    
    # Verify recent files have BEHAVIOR_IDs
    print(f"\nVerifying recent test files...")
    recent_dirs = [
        'tests/unit/governance',
        'tests/unit/interface/api',
        'tests/unit/search',
        'tests/unit/segmentation',
    ]
    
    all_have_ids = True
    for dir_path in recent_dirs:
        full_path = BASE_PATH / dir_path
        if full_path.exists():
            for py_file in sorted(full_path.glob('test_*.py')):
                with open(py_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                test_count = len(re.findall(r'def test_\w+', content))
                id_count = content.count('BEHAVIOR_ID:')
                
                if test_count != id_count:
                    print(f"  ⚠️ {py_file.name}: {test_count} tests, {id_count} BEHAVIOR_IDs")
                    all_have_ids = False
    
    if all_have_ids:
        print(f"  ✅ All test files have BEHAVIOR_IDs")
    
    print(f"\n{'=' * 70}")
    print("VERIFICATION COMPLETE")
    print(f"{'=' * 70}")
    print(f"\nFinal Coverage: {len(behaviors)} behaviors mapped ({coverage.get('coverage_percentage', 0)}%)")
    print(f"Status: {coverage.get('status', 'UNKNOWN')}")

if __name__ == '__main__':
    main()

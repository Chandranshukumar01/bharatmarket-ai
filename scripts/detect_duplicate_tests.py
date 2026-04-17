#!/usr/bin/env python3
"""
Duplicate Test File Detector

Usage:
    python scripts/detect_duplicate_tests.py [directory]
    
Default directory: tests_legacy/

Detects duplicate test files based on naming patterns:
- *_phase*.py - phased development versions
- *_quality*.py - quality improvement versions  
- *.backup - backup files
- *_old*.py - old versions
- *_v[0-9]*.py - versioned files
- *_v2.py, *_v3.py, etc - explicit versions

Returns:
    JSON list of duplicates to review/remove
"""

import os
import sys
import json
import re
from pathlib import Path
from collections import defaultdict


# Priority rules: lower number = keep, higher number = candidate for removal
PRIORITY_PATTERNS = [
    (r'\.backup$', 100, 'BACKUP'),
    (r'_phase\d+\.py$', 90, 'PHASE'),
    (r'_quality_.*\.py$', 80, 'QUALITY'),
    (r'_old\.py$', 70, 'OLD'),
    (r'_v\d+\.py$', 60, 'VERSIONED'),
    (r'_legacy\.py$', 60, 'LEGACY'),
    (r'_hardened\.py$', 50, 'HARDENED'),
    (r'_surgical\.py$', 50, 'SURGICAL'),
    (r'_lite\.py$', 40, 'LITE'),
    (r'_redteam_.*\.py$', 40, 'REDTEAM'),
    (r'_shield_.*\.py$', 40, 'SHIELD'),
    (r'_critical\.py$', 30, 'CRITICAL'),
    (r'_industrial\.py$', 30, 'INDUSTRIAL'),
]


def get_file_priority(filename):
    """Returns (priority_score, category) for a file. Lower = keep."""
    for pattern, score, category in PRIORITY_PATTERNS:
        if re.search(pattern, filename, re.IGNORECASE):
            return score, category
    return 0, 'BASE'  # Base files have lowest score (keep them)


def find_duplicate_groups(directory):
    """Find groups of files that appear to be duplicates."""
    test_files = list(Path(directory).rglob('test_*.py'))
    
    # Group by base name (removing version suffixes)
    groups = defaultdict(list)
    
    for filepath in test_files:
        filename = filepath.name
        
        # Extract base name by removing known suffixes
        base = filename
        for pattern, _, _ in PRIORITY_PATTERNS:
            base = re.sub(pattern, '', base, flags=re.IGNORECASE)
        
        # Also handle _phaseN, _vN patterns specifically
        base = re.sub(r'_phase\d+\.py$', '', base, flags=re.IGNORECASE)
        base = re.sub(r'_v\d+\.py$', '', base, flags=re.IGNORECASE)
        
        # Normalize: remove .py extension and any double underscores
        base = base.replace('.py', '')
        base = base.replace('__', '_')
        base = base.strip('_')
        
        groups[base].append(filepath)
    
    # Only return groups with more than one file (potential duplicates)
    return {k: v for k, v in groups.items() if len(v) > 1}


def analyze_duplicates(directory):
    """Analyze duplicate files and generate report."""
    duplicate_groups = find_duplicate_groups(directory)
    
    results = []
    total_duplicates = 0
    
    for base_name, files in sorted(duplicate_groups.items()):
        # Sort by priority (lowest first = keep, highest = remove)
        files_with_priority = []
        for f in files:
            priority, category = get_file_priority(f.name)
            files_with_priority.append({
                'path': str(f),
                'name': f.name,
                'priority': priority,
                'category': category,
                'size': f.stat().st_size,
            })
        
        files_with_priority.sort(key=lambda x: x['priority'])
        
        # First file is the keeper (lowest priority)
        keeper = files_with_priority[0]
        to_remove = files_with_priority[1:]
        
        # Determine action: DELETE or MERGE
        # MERGE if duplicate is >2x size of keeper (likely has more coverage)
        SIZE_RATIO_THRESHOLD = 2.0
        
        files_to_delete = []
        files_to_merge = []
        
        for dup in to_remove:
            size_ratio = dup['size'] / max(keeper['size'], 1)  # avoid div by zero
            if size_ratio > SIZE_RATIO_THRESHOLD:
                dup['size_ratio'] = round(size_ratio, 2)
                dup['action'] = 'MERGE'
                files_to_merge.append(dup)
            else:
                dup['action'] = 'DELETE'
                files_to_delete.append(dup)
        
        group_info = {
            'base_name': base_name,
            'keeper': keeper,
            'duplicates_to_delete': files_to_delete,
            'duplicates_to_merge': files_to_merge,
            'duplicate_count': len(to_remove),
            'potential_savings_bytes': sum(f['size'] for f in files_to_delete),
            'requires_merge_review': len(files_to_merge) > 0,
        }
        
        results.append(group_info)
        total_duplicates += len(to_remove)
    
    return {
        'directory': directory,
        'duplicate_groups': len(results),
        'total_duplicate_files': total_duplicates,
        'groups': results,
    }


def print_report(report):
    """Print human-readable report."""
    print("=" * 80)
    print(f"DUPLICATE TEST FILE DETECTION REPORT")
    print(f"Directory: {report['directory']}")
    print("=" * 80)
    print()
    
    print(f"Found {report['duplicate_groups']} duplicate groups")
    print(f"Total duplicate files: {report['total_duplicate_files']}")
    print()
    
    for group in report['groups']:
        print(f"\n{'='*60}")
        print(f"GROUP: {group['base_name']}")
        print(f"{'='*60}")
        
        # Keeper
        k = group['keeper']
        print(f"\n  [KEEP] {k['name']}")
        print(f"     Priority: {k['priority']} ({k['category']})")
        print(f"     Size: {k['size']} bytes")
        
        # Duplicates to MERGE (larger files)
        if group.get('duplicates_to_merge'):
            print(f"\n  [! MERGE REVIEW] ({len(group['duplicates_to_merge'])} files - larger than keeper):")
            for dup in group['duplicates_to_merge']:
                print(f"     - {dup['name']}")
                print(f"       Priority: {dup['priority']} ({dup['category']})")
                print(f"       Size: {dup['size']} bytes ({dup['size_ratio']}x larger)")
                print(f"       ACTION: Review content, merge valuable tests into keeper")
        
        # Duplicates to DELETE
        if group.get('duplicates_to_delete'):
            print(f"\n  [DELETE] ({len(group['duplicates_to_delete'])} files - safe to remove):")
            for dup in group['duplicates_to_delete']:
                print(f"     - {dup['name']}")
                print(f"       Priority: {dup['priority']} ({dup['category']})")
                print(f"       Size: {dup['size']} bytes")
    
    print()
    print("=" * 80)
    print("RECOMMENDATION SUMMARY")
    print("=" * 80)
    
    total_savings = sum(g['potential_savings_bytes'] for g in report['groups'])
    merge_count = sum(len(g.get('duplicates_to_merge', [])) for g in report['groups'])
    delete_count = sum(len(g.get('duplicates_to_delete', [])) for g in report['groups'])
    
    print(f"Potential file count reduction: {delete_count} files (DELETE) + {merge_count} files (MERGE REVIEW)")
    print(f"Potential disk space savings: {total_savings:,} bytes ({total_savings/1024/1024:.2f} MB)")
    print(f"Files requiring manual merge review: {merge_count}")
    print()
    print("Files to KEEP by category:")
    keepers = [g['keeper'] for g in report['groups']]
    by_category = defaultdict(list)
    for k in keepers:
        by_category[k['category']].append(k['name'])
    
    for cat, files in sorted(by_category.items()):
        print(f"  {cat}: {len(files)} files")
    
    print()
    print("Files to REMOVE by category:")
    all_dups = []
    for g in report['groups']:
        all_dups.extend(g['duplicates'])
    
    by_category = defaultdict(list)
    for d in all_dups:
        by_category[d['category']].append(d['name'])
    
    for cat, files in sorted(by_category.items(), key=lambda x: -len(x[1])):
        print(f"  {cat}: {len(files)} files")


def main():
    directory = sys.argv[1] if len(sys.argv) > 1 else "tests_legacy"
    
    if not os.path.exists(directory):
        print(f"Error: Directory '{directory}' not found")
        sys.exit(1)
    
    report = analyze_duplicates(directory)
    
    # Print human-readable report
    print_report(report)
    
    # Also save JSON for programmatic use
    json_path = "duplicate_detection_report.json"
    with open(json_path, 'w') as f:
        json.dump(report, f, indent=2)
    
    print()
    print(f"JSON report saved to: {json_path}")
    
    # Return exit code based on duplicates found
    sys.exit(1 if report['total_duplicate_files'] > 0 else 0)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Systematic Behavior Mapping Tool
Maps all unmapped test files to BEHAVIOR_REGISTRY.json
"""

import os
import re
import json
from pathlib import Path

# Directories to scan with their prefixes
DIRECTORIES = {
    'tests/unit/governance': 'GOV',
    'tests/unit/interface/api': 'INT_API',
    'tests/unit/interface/services': 'INT_SVC',
    'tests/unit/search': 'SRCH',
    'tests/unit/segmentation': 'SEG',
    'tests/unit/services': 'SVC',
    'tests/unit/persistence': 'PERS',
    'tests/unit/observability': 'OBS',
    'tests/unit/prediction': 'PRED',
    'tests/unit/property': 'PROP',
    'tests/unit/quality_control': 'QC',
    'tests/unit/domain/ai/vector_store': 'VECTOR',
    'tests/unit/domain/communication': 'COMM',
    'tests/unit/concurrency': 'CONC',
}

def count_tests_in_file(filepath):
    """Count test functions in a file."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        tests = re.findall(r'def test_\w+', content)
        return len(tests), tests
    except Exception as e:
        return 0, []

def extract_test_functions(filepath):
    """Extract test function names and their docstrings."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Pattern to match test functions with docstrings
        pattern = r'def (test_\w+)\([^)]*\):\s*\n\s*"""([^"]*)"""'
        matches = re.findall(pattern, content, re.DOTALL)
        
        # Also match single line docstrings
        pattern2 = r'def (test_\w+)\([^)]*\):\s*\n\s*"([^"]*)"\s*\n'
        matches2 = re.findall(pattern2, content)
        
        all_matches = matches + matches2
        
        # If no docstrings found, just get function names
        if not all_matches:
            tests = re.findall(r'def (test_\w+)', content)
            return [(t, "") for t in tests]
        
        return all_matches
    except Exception as e:
        return []

def scan_directory(base_path, dir_path, prefix):
    """Scan a directory for test files."""
    full_path = os.path.join(base_path, dir_path)
    if not os.path.exists(full_path):
        return {}
    
    results = {}
    files = [f for f in os.listdir(full_path) if f.startswith('test_') and f.endswith('.py')]
    
    for f in sorted(files):
        filepath = os.path.join(full_path, f)
        count, test_names = count_tests_in_file(filepath)
        test_details = extract_test_functions(filepath)
        
        results[f] = {
            'path': filepath,
            'count': count,
            'test_names': test_names,
            'test_details': test_details
        }
    
    return results

def main():
    base_path = 'e:/MBA CSE project/bharatmarket-ai'
    
    print("=" * 60)
    print("BEHAVIOR MAPPING INVENTORY")
    print("=" * 60)
    
    inventory = {}
    total_files = 0
    total_tests = 0
    
    for dir_path, prefix in DIRECTORIES.items():
        results = scan_directory(base_path, dir_path, prefix)
        if results:
            key = dir_path.replace('tests/unit/', '')
            inventory[key] = {
                'prefix': prefix,
                'files': results
            }
            
            files = len(results)
            tests = sum(r['count'] for r in results.values())
            total_files += files
            total_tests += tests
            
            print(f"\n{key} (prefix: {prefix})")
            print(f"  Files: {files}, Tests: {tests}")
            for fname, data in sorted(results.items()):
                print(f"    - {fname}: {data['count']} tests")
    
    print(f"\n{'=' * 60}")
    print(f"TOTAL: {total_files} files, {total_tests} tests")
    print(f"{'=' * 60}")
    
    # Save inventory
    output_path = os.path.join(base_path, 'test_inventory.json')
    with open(output_path, 'w') as f:
        json.dump(inventory, f, indent=2)
    
    print(f"\nInventory saved to: {output_path}")
    return inventory

if __name__ == '__main__':
    main()

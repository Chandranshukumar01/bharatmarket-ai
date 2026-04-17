#!/usr/bin/env python3
"""
Tag REVIEW tests with failure protection metadata.
Generates tags for tests that protect failure modes.
"""

import os
import ast
import json
from pathlib import Path
from datetime import datetime


def analyze_test_file(filepath):
    """Analyze a test file to determine failure protection."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        tree = ast.parse(content)
        
        # Extract test functions and classes
        test_functions = []
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                if node.name.startswith('test_'):
                    docstring = ast.get_docstring(node) or ""
                    test_functions.append({
                        'name': node.name,
                        'docstring': docstring[:100] if docstring else ""
                    })
        
        # Check for failure protection markers
        has_failure_protection = 'FAILURE_PROTECTED' in content
        has_failure_mode = 'failure_mode' in content.lower()
        has_critical = 'critical' in content.lower()
        
        return {
            'filepath': str(filepath),
            'test_count': len(test_functions),
            'has_failure_protection': has_failure_protection,
            'has_failure_mode': has_failure_mode,
            'has_critical': has_critical,
            'tests': test_functions[:5]  # First 5 tests as sample
        }
    except Exception as e:
        return {
            'filepath': str(filepath),
            'error': str(e)
        }


def categorize_test(analysis):
    """Categorize test based on analysis."""
    if analysis.get('has_failure_protection') or analysis.get('has_failure_mode'):
        return 'PROTECT'
    elif analysis.get('has_critical'):
        return 'KEEP'
    else:
        return 'REVIEW'


def generate_tag(analysis):
    """Generate failure protection tag for test file."""
    category = categorize_test(analysis)
    
    if category == 'PROTECT':
        return f"""# FAILURE_PROTECTION: Confirmed
# CATEGORY: PROTECT
# STATUS: Tagged
# REVIEW_DATE: {datetime.now().strftime('%Y-%m-%d')}
# TESTS: {analysis.get('test_count', 0)}
"""
    elif category == 'KEEP':
        return f"""# FAILURE_PROTECTION: Partial
# CATEGORY: KEEP  
# STATUS: Reviewed
# REVIEW_DATE: {datetime.now().strftime('%Y-%m-%d')}
# TESTS: {analysis.get('test_count', 0)}
"""
    else:
        return f"""# FAILURE_PROTECTION: Unknown
# CATEGORY: REVIEW
# STATUS: Needs Manual Review
# REVIEW_DATE: {datetime.now().strftime('%Y-%m-%d')}
# TESTS: {analysis.get('test_count', 0)}
# ACTION: Determine which failure mode(s) this protects
"""


def scan_tests_directory(tests_dir='tests'):
    """Scan tests directory and generate tagging report."""
    results = {
        'PROTECT': [],
        'KEEP': [],
        'REVIEW': [],
        'errors': []
    }
    
    for root, dirs, files in os.walk(tests_dir):
        # Skip failure_protection (already tagged)
        if 'failure_protection' in root:
            continue
        # Skip archive
        if '_archive' in root:
            continue
            
        for file in files:
            if file.startswith('test_') and file.endswith('.py'):
                filepath = Path(root) / file
                analysis = analyze_test_file(filepath)
                
                if 'error' in analysis:
                    results['errors'].append(analysis)
                else:
                    category = categorize_test(analysis)
                    results[category].append(analysis)
    
    return results


def main():
    print("Scanning tests directory for tagging...")
    results = scan_tests_directory()
    
    print(f"\n{'='*60}")
    print("TEST TAGGING REPORT")
    print(f"{'='*60}")
    
    for category in ['PROTECT', 'KEEP', 'REVIEW']:
        tests = results[category]
        print(f"\n{category}: {len(tests)} tests")
        for test in tests[:5]:  # Show first 5
            print(f"  - {test['filepath']} ({test.get('test_count', 0)} tests)")
        if len(tests) > 5:
            print(f"  ... and {len(tests) - 5} more")
    
    if results['errors']:
        print(f"\nErrors: {len(results['errors'])} files")
    
    # Save report
    with open('reports/test_tagging_report.json', 'w') as f:
        json.dump(results, f, indent=2, default=str)
    
    print(f"\n{'='*60}")
    print("Report saved to: reports/test_tagging_report.json")
    print(f"{'='*60}")
    
    return results


if __name__ == '__main__':
    main()

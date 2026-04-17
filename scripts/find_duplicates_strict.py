"""Strict duplicate detection using AST + semantics."""
import ast
import sys
from pathlib import Path
from collections import defaultdict

def get_func_signature(node):
    """Extract function signature for comparison."""
    calls = []
    asserts = []
    
    for child in ast.walk(node):
        if isinstance(child, ast.Call):
            if isinstance(child.func, ast.Name):
                calls.append(child.func.id)
            elif isinstance(child.func, ast.Attribute):
                calls.append(child.func.attr)
        elif isinstance(child, ast.Assert):
            if isinstance(child.test, ast.Compare):
                left = ast.dump(child.test.left)[:50] if hasattr(child.test, 'left') else 'compare'
                ops = [type(op).__name__ for op in child.test.ops]
                asserts.append(f'assert:{left}:{ops[0] if ops else "cmp"}')
            elif isinstance(child.test, ast.BoolOp):
                asserts.append(f'assert:bool:{type(child.test.op).__name__}')
            elif isinstance(child.test, ast.Call):
                if isinstance(child.test.func, ast.Name):
                    asserts.append(f'assert:call:{child.test.func.id}')
                else:
                    asserts.append('assert:call')
            else:
                asserts.append(f'assert:{type(child.test).__name__}')
    
    return {
        'calls': sorted(set(calls)),
        'asserts': sorted(asserts),
        'name': node.name
    }

def find_strict_duplicates(filepath):
    """Find tests with same calls and same assertions."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            tree = ast.parse(f.read())
    except Exception as e:
        return []
    
    test_funcs = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name.startswith('test_'):
            sig = get_func_signature(node)
            key = (tuple(sig['calls']), tuple(sig['asserts']))
            test_funcs.append((node.name, key, node.lineno, sig))
    
    groups = defaultdict(list)
    for name, key, lineno, sig in test_funcs:
        if key[0] or key[1]:
            groups[key].append((name, lineno, sig))
    
    duplicates = []
    for key, tests in groups.items():
        if len(tests) >= 2:
            calls, asserts = key
            if len(asserts) > 0 and len(set(t[0] for t in tests)) > 1:
                duplicates.append({
                    'file': str(filepath),
                    'tests': tests,
                    'calls': calls,
                    'asserts': asserts
                })
    
    return duplicates

if __name__ == '__main__':
    unit_dir = Path('tests/unit')
    all_duplicates = []

    for pyfile in unit_dir.rglob('test_*.py'):
        if pyfile.stat().st_size > 3000:
            dups = find_strict_duplicates(pyfile)
            all_duplicates.extend(dups)

    print('=== STRICT DUPLICATE ANALYSIS (AST + Semantics) ===')
    print(f'Files with potential duplicates: {len(all_duplicates)}')

    for dup in all_duplicates[:10]:
        print(f'\n{dup["file"]}:')
        print(f'  Calls: {list(dup["calls"])[:3]}...')
        print(f'  Assertions: {list(dup["asserts"])[:3]}...')
        for name, lineno, _ in dup['tests'][:3]:
            print(f'    Line {lineno}: {name}')
        if len(dup['tests']) > 3:
            print(f'    ... and {len(dup["tests"]) - 3} more')

    print(f'\nTotal duplicate groups: {len(all_duplicates)}')

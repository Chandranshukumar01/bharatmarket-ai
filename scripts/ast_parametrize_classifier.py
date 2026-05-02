"""Parametrize Classifier Engine — Phase 5.

Classifies test clusters into 3 Tiers for safe parametrization:
- Tier 1: SAFE AUTO-MERGE (Only literal inputs differ)
- Tier 2: SEMI-AUTO (Minor differences, same assertions/structure)
- Tier 3: DO NOT MERGE (Different assertions, side-effects, safe-guards)
"""

import ast
import json
import re
from collections import defaultdict
from pathlib import Path
import sys

SCAN_ROOT = Path("tests/unit")

def get_base_name(name: str) -> str:
    patterns = [
        r'_success$', r'_failure$', r'_valid$', r'_invalid$', r'_error$',
        r'_raises$', r'_missing.*$', r'_empty.*$', r'_null.*$', r'_with_.*$',
        r'_when_.*$', r'_if_.*$', r'_on_.*$'
    ]
    base = name
    for p in patterns:
        base = re.sub(p, '', base)
    if base == name:
        parts = name.split('_')
        if len(parts) > 3:
            return '_'.join(parts[:-1])
    return base

def is_exception_test(node: ast.FunctionDef) -> bool:
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            func = n.func
            if isinstance(func, ast.Attribute) and func.attr == "raises":
                return True
    return False

def get_assertion_types(node: ast.FunctionDef) -> list[str]:
    types = []
    for n in ast.walk(node):
        if isinstance(n, ast.Assert):
            if isinstance(n.test, ast.Compare):
                types.append(type(n.test.ops[0]).__name__)
            else:
                types.append("Truth")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "raises":
            types.append("Raises")
    return sorted(types)

def extract_calls(node: ast.FunctionDef) -> set[str]:
    calls = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            if isinstance(n.func, ast.Name):
                calls.add(n.func.id)
            elif isinstance(n.func, ast.Attribute):
                calls.add(n.func.attr)
    return calls

def ast_trees_match_shape(node1: ast.AST, node2: ast.AST) -> bool:
    """Check if two ASTs are identical EXCEPT for constants/literals."""
    if type(node1) != type(node2):
        return False
        
    if isinstance(node1, ast.Constant):
        return True # We allow constants to differ!
        
    if isinstance(node1, ast.Name):
        return node1.id == node2.id
        
    if isinstance(node1, ast.arg):
        return node1.arg == node2.arg

    if isinstance(node1, ast.Attribute):
        return node1.attr == node2.attr

    # Compare fields recursively
    for field, value1 in ast.iter_fields(node1):
        value2 = getattr(node2, field, None)
        
        if isinstance(value1, list):
            if not isinstance(value2, list) or len(value1) != len(value2):
                if field == "body" and abs(len(value1) - len(getattr(node2, field, []))) > 0:
                     return False # Must have same number of statements
                return False
            for v1, v2 in zip(value1, value2):
                if isinstance(v1, ast.AST):
                    if not ast_trees_match_shape(v1, v2):
                        return False
                elif v1 != v2:
                    return False
        elif isinstance(value1, ast.AST):
            if not isinstance(value2, ast.AST) or not ast_trees_match_shape(value1, value2):
                return False
        elif value1 != value2:
            # We ignore line numbers in AST comparisons
            pass

    return True

def classify_cluster(cluster_tests: list[dict]) -> int:
    """Returns 1, 2, or 3 based on the safety tier."""
    if len(cluster_tests) < 2:
        return 3

    base_node = cluster_tests[0]["node"]
    base_asserts = get_assertion_types(base_node)
    base_calls = extract_calls(base_node)
    base_is_exc = cluster_tests[0]["is_exception"]
    
    tier = 1
    
    for other in cluster_tests[1:]:
        other_node = other["node"]
        
        # Rule: Same assertion structure/types
        if get_assertion_types(other_node) != base_asserts:
            return 3 # Tier 3: Different assertions
            
        # Rule: Don't mix exceptions and successes
        if other["is_exception"] != base_is_exc:
            return 3 # Tier 3: Mixed exception/success
            
        # Rule: Same function under test (calls must roughly match)
        if extract_calls(other_node) != base_calls:
            tier = max(tier, 2) # Tier 2: Different calls/mocks
            
        # Rule: Only literal differences
        if not ast_trees_match_shape(base_node, other_node):
            tier = max(tier, 2) # Tier 2: Structural differences, not just literals

    return tier

def scan_file(file_path: Path) -> dict:
    try:
        source = file_path.read_text(encoding="utf-8")
        tree = ast.parse(source)
    except Exception:
        return {}

    tests = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("test_"):
                tests.append({
                    "name": node.name,
                    "lineno": node.lineno,
                    "is_exception": is_exception_test(node),
                    "node": node
                })

    clusters = defaultdict(list)
    for t in tests:
        base = get_base_name(t["name"])
        clusters[f"{base}"].append(t)

    results = {1: [], 2: [], 3: []}
    
    for key, funcs in clusters.items():
        if len(funcs) > 1:
            tier = classify_cluster(funcs)
            results[tier].append({
                "group": key,
                "tests": [{"name": t["name"], "line": t["lineno"]} for t in funcs]
            })
            
    return results

def main():
    test_files = sorted(SCAN_ROOT.rglob("test_*.py"))
    
    tier1, tier2, tier3 = [], [], []
    
    for f in test_files:
        res = scan_file(f)
        if not res: continue
        
        if res[1]: tier1.append((str(f), res[1]))
        if res[2]: tier2.append((str(f), res[2]))
        if res[3]: tier3.append((str(f), res[3]))

    def count_tests(tier_list):
        return sum(len(cluster["tests"]) for f, clusters in tier_list for cluster in clusters)
        
    def count_clusters(tier_list):
        return sum(len(clusters) for f, clusters in tier_list)

    print("="*50)
    print("PHASE 5: TIERED CLASSIFICATION RESULTS")
    print("="*50)
    print(f"Tier 1 (Safe Auto-Merge):   {count_clusters(tier1)} clusters ({count_tests(tier1)} tests)")
    print(f"Tier 2 (Semi-Auto/Human):   {count_clusters(tier2)} clusters ({count_tests(tier2)} tests)")
    print(f"Tier 3 (Do Not Merge):      {count_clusters(tier3)} clusters ({count_tests(tier3)} tests)")
    
    # Save Tier 1 to a file for immediate execution
    with open("tier1_clusters.json", "w") as out:
        out.write(json.dumps([{"file": f, "clusters": c} for f, c in tier1], indent=2))
        
    with open("tier2_clusters.json", "w") as out:
        out.write(json.dumps([{"file": f, "clusters": c} for f, c in tier2], indent=2))

if __name__ == "__main__":
    main()

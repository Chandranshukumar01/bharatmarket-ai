#!/usr/bin/env python3
"""
Semantic Overlap Detector - BEHAVIOR-BASED CLUSTERING

Detects duplicate tests by:
- Import patterns (what modules they test)
- Function signatures under test
- Assertion patterns
- Mock usage patterns

Usage:
    python scripts/semantic_overlap_detector.py tests_legacy

Output:
    semantic_overlap_report.json - Machine-readable behavior clusters
"""

import sys
import json
import re
from pathlib import Path
from collections import defaultdict
from dataclasses import dataclass, asdict
from typing import List, Dict


@dataclass
class TestFingerprint:
    """Semantic fingerprint of a test file."""

    filepath: str
    filename: str
    imports: List[str]
    test_functions: List[str]
    mocked_modules: List[str]
    assertion_patterns: List[str]
    setup_patterns: List[str]
    function_under_test: List[str]  # What function/method being tested

    def to_dict(self):
        return asdict(self)


def extract_imports(filepath: Path) -> List[str]:
    """Extract import statements from Python file."""
    imports = []
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

        # Match 'from X import Y' and 'import X'
        from_imports = re.findall(r"from\s+([\w.]+)\s+import", content)
        direct_imports = re.findall(r"^import\s+([\w.]+)", content, re.MULTILINE)

        imports = list(set(from_imports + direct_imports))
    except:
        pass

    return sorted(imports)


def extract_test_functions(filepath: Path) -> List[str]:
    """Extract test function names."""
    functions = []
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

        # Match 'def test_xxx()'
        test_funcs = re.findall(r"def\s+(test_\w+)", content)
        functions = test_funcs
    except:
        pass

    return sorted(functions)


def extract_mocked_modules(filepath: Path) -> List[str]:
    """Extract mocked modules from patch/mock statements."""
    mocked = []
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

        # Match patch("module.path") or @patch('module.path')
        patch_patterns = re.findall(r'patch\(["\']([\w.]+)["\']', content)
        mock_patterns = re.findall(r"MagicMock\(\)\s*\.\s*(\w+)", content)

        mocked = list(set(patch_patterns))
    except:
        pass

    return sorted(mocked)


def extract_assertion_patterns(filepath: Path) -> List[str]:
    """Extract assertion patterns (assert_xxx or assert xxx)."""
    patterns = []
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

        # Match assert statements
        assert_patterns = re.findall(r"assert\s+(\w+)", content)
        # Match pytest assert methods
        pytest_asserts = re.findall(r"assert\w+\(", content)

        patterns = list(set(assert_patterns + pytest_asserts))
    except:
        pass

    return sorted(patterns)


def extract_function_under_test(filepath: Path, filename: str) -> List[str]:
    """
    Infer what function/class is being tested from filename and content.

    Example:
        test_prediction_service.py -> prediction_service
        test_segmentation.py -> segmentation
    """
    candidates = []

    # From filename: remove 'test_' prefix and '.py' suffix
    base_name = filename.replace("test_", "").replace(".py", "")
    candidates.append(base_name)

    # Try to find in content
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

        # Look for common patterns
        # Class instantiation: ClassName(
        class_patterns = re.findall(r"(\w+)\s*\([^)]*\)\s*->", content)
        # Function calls: function_name(
        func_calls = re.findall(r"(\w+)\s*\([^)]*\)", content)

        # Filter out test functions and common words
        exclude = {
            "test",
            "pytest",
            "print",
            "len",
            "range",
            "str",
            "int",
            "float",
            "list",
            "dict",
        }
        potential = [
            c
            for c in class_patterns + func_calls
            if c not in exclude and not c.startswith("_")
        ]

        candidates.extend(potential[:5])  # Top 5 candidates
    except:
        pass

    return list(set(candidates))


def analyze_test_file(filepath: Path) -> TestFingerprint:
    """Create semantic fingerprint for a test file."""
    return TestFingerprint(
        filepath=str(filepath),
        filename=filepath.name,
        imports=extract_imports(filepath),
        test_functions=extract_test_functions(filepath),
        mocked_modules=extract_mocked_modules(filepath),
        assertion_patterns=extract_assertion_patterns(filepath),
        setup_patterns=[],  # Could add fixture detection
        function_under_test=extract_function_under_test(filepath, filepath.name),
    )


def compute_similarity(fp1: TestFingerprint, fp2: TestFingerprint) -> Dict[str, float]:
    """
    Compute semantic similarity between two test files.
    Returns scores for different dimensions.
    """
    scores = {}

    # Import overlap (Jaccard similarity)
    imports1 = set(fp1.imports)
    imports2 = set(fp2.imports)
    if imports1 and imports2:
        intersection = len(imports1 & imports2)
        union = len(imports1 | imports2)
        scores["import_similarity"] = intersection / union if union > 0 else 0
    else:
        scores["import_similarity"] = 0

    # Function under test overlap
    func1 = set(fp1.function_under_test)
    func2 = set(fp2.function_under_test)
    if func1 and func2:
        intersection = len(func1 & func2)
        union = len(func1 | func2)
        scores["function_similarity"] = intersection / union if union > 0 else 0
    else:
        scores["function_similarity"] = 0

    # Mock overlap (tests likely the same code if mocking same things)
    mocks1 = set(fp1.mocked_modules)
    mocks2 = set(fp2.mocked_modules)
    if mocks1 and mocks2:
        intersection = len(mocks1 & mocks2)
        union = len(mocks1 | mocks2)
        scores["mock_similarity"] = intersection / union if union > 0 else 0
    else:
        scores["mock_similarity"] = 0

    # Test function name overlap
    tests1 = set(fp1.test_functions)
    tests2 = set(fp2.test_functions)
    if tests1 and tests2:
        intersection = len(tests1 & tests2)
        # Use max as denominator (different test counts allowed)
        denominator = max(len(tests1), len(tests2))
        scores["test_name_similarity"] = (
            intersection / denominator if denominator > 0 else 0
        )
    else:
        scores["test_name_similarity"] = 0

    # Overall similarity (weighted average)
    weights = {
        "import_similarity": 0.3,
        "function_similarity": 0.3,
        "mock_similarity": 0.25,
        "test_name_similarity": 0.15,
    }

    overall = sum(scores[k] * weights[k] for k in weights.keys())
    scores["overall_similarity"] = overall

    return scores


def find_semantic_clusters(
    directory: Path, similarity_threshold: float = 0.6
) -> List[Dict]:
    """
    Find clusters of semantically similar test files.

    Args:
        directory: Directory to scan
        similarity_threshold: Minimum overall similarity to consider as cluster

    Returns:
        List of cluster dictionaries
    """
    print(f"Scanning {directory} for test files...")

    # Find all test files
    test_files = list(directory.rglob("test_*.py"))
    print(f"Found {len(test_files)} test files")

    # Create fingerprints
    print("Creating semantic fingerprints...")
    fingerprints = {}
    for filepath in test_files:
        fp = analyze_test_file(filepath)
        fingerprints[filepath.name] = fp

    # Find similar pairs
    print("Computing semantic similarities...")
    clusters = defaultdict(list)
    processed = set()

    for name1, fp1 in fingerprints.items():
        if name1 in processed:
            continue

        cluster = [fp1]

        for name2, fp2 in fingerprints.items():
            if name1 == name2 or name2 in processed:
                continue

            similarity = compute_similarity(fp1, fp2)

            if similarity["overall_similarity"] >= similarity_threshold:
                cluster.append(fp2)
                processed.add(name2)

        if len(cluster) > 1:
            clusters[name1] = cluster
            processed.add(name1)

    # Convert to report format
    report_clusters = []
    for base_name, cluster_files in clusters.items():
        # Find best keeper (most imports = most comprehensive)
        keeper = max(cluster_files, key=lambda x: len(x.imports))

        report_clusters.append(
            {
                "base_name": base_name,
                "cluster_size": len(cluster_files),
                "keeper": keeper.to_dict(),
                "variants": [f.to_dict() for f in cluster_files if f != keeper],
                "semantic_match_score": compute_similarity(
                    keeper,
                    [f for f in cluster_files if f != keeper][0]
                    if len(cluster_files) > 1
                    else keeper,
                )["overall_similarity"],
            }
        )

    return report_clusters


def generate_merge_recommendations(clusters: List[Dict]) -> Dict:
    """Generate specific merge recommendations for each cluster."""
    recommendations = {}

    for cluster in clusters:
        base = cluster["base_name"]
        keeper = cluster["keeper"]
        variants = cluster["variants"]

        rec = {
            "action": "MERGE_REVIEW",
            "reason": f"{cluster['cluster_size']} semantically similar files detected",
            "keeper": keeper["filepath"],
            "keeper_size": len(keeper["test_functions"]),
            "variants_to_merge": [],
            "variants_to_delete": [],
        }

        for variant in variants:
            variant_path = variant["filepath"]
            variant_size = len(variant["test_functions"])

            # Decision logic
            if variant_size > len(keeper["test_functions"]):
                # Variant has more tests - likely more comprehensive
                rec["variants_to_merge"].append(
                    {
                        "path": variant_path,
                        "reason": f"More test functions ({variant_size} vs {len(keeper['test_functions'])})",
                        "unique_assertions": list(
                            set(variant["assertion_patterns"])
                            - set(keeper["assertion_patterns"])
                        ),
                    }
                )
            else:
                rec["variants_to_delete"].append(
                    {"path": variant_path, "reason": "Subset of keeper functionality"}
                )

        recommendations[base] = rec

    return recommendations


def main():
    directory = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("tests_legacy")

    if not directory.exists():
        print(f"Error: Directory '{directory}' not found")
        sys.exit(1)

    # Find semantic clusters
    clusters = find_semantic_clusters(directory, similarity_threshold=0.6)

    # Generate recommendations
    recommendations = generate_merge_recommendations(clusters)

    # Build report
    report = {
        "directory": str(directory),
        "total_clusters": len(clusters),
        "total_files_in_clusters": sum(c["cluster_size"] for c in clusters),
        "clusters": clusters,
        "recommendations": recommendations,
        "summary": {
            "files_to_merge_review": len(
                [r for r in recommendations.values() if r["variants_to_merge"]]
            ),
            "files_safe_to_delete": len(
                [r for r in recommendations.values() if r["variants_to_delete"]]
            ),
        },
    }

    # Save report
    report_path = "semantic_overlap_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)

    # Print summary
    print("\n" + "=" * 80)
    print("SEMANTIC OVERLAP DETECTION REPORT")
    print("=" * 80)
    print(f"\nFound {len(clusters)} semantic clusters")
    print(
        f"Total files involved: {report['summary']['files_to_merge_review'] + report['summary']['files_safe_to_delete']}"
    )
    print("\nRecommendations:")
    print(
        f"  - Files requiring MERGE review: {report['summary']['files_to_merge_review']}"
    )
    print(f"  - Files safe to DELETE: {report['summary']['files_safe_to_delete']}")

    print("\nTop Clusters by Similarity:")
    for cluster in sorted(
        clusters, key=lambda x: x["semantic_match_score"], reverse=True
    )[:5]:
        print(f"\n  {cluster['base_name']}")
        print(f"    Cluster size: {cluster['cluster_size']}")
        print(f"    Similarity score: {cluster['semantic_match_score']:.2%}")
        print(f"    Keeper: {cluster['keeper']['filename']}")
        print(f"    Variants: {[v['filename'] for v in cluster['variants']]}")

    print(f"\nFull report saved to: {report_path}")


if __name__ == "__main__":
    main()

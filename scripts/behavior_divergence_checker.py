#!/usr/bin/env python3
"""
Behavior Divergence Checker - v4 ZERO-LOSS MODE

Prevents over-merging by detecting when semantically similar tests
actually test DIFFERENT behaviors (failure modes, timing, edge cases).

CRITICAL RULE:
If tests fail for DIFFERENT reasons → DO NOT MERGE

Usage:
    python scripts/behavior_divergence_checker.py <file1> <file2>
    python scripts/behavior_divergence_checker.py --batch semantic_overlap_report.json

Exit codes:
    0 = Safe to merge (behaviorally identical)
    1 = DIVERGENT BEHAVIOR - KEEP BOTH
    2 = Error
"""

import sys
import json
import re
from pathlib import Path
from dataclasses import dataclass
from typing import List, Dict, Set


@dataclass
class BehaviorSignature:
    """Captures what a test actually verifies (not just structure)."""

    exception_types: Set[str]  # What exceptions are tested
    retry_patterns: Set[str]  # retry, backoff, circuit breaker
    timeout_thresholds: List[float]  # timeout=5.0, etc.
    failure_triggers: Set[str]  # What causes the failure
    mock_strategies: Set[str]  # side_effect vs return_value
    assertion_depth: int  # How many nested asserts
    state_mutations: Set[str]  # What state changes


@dataclass
class IntentSignature:
    """v4.1: Captures test intent and domain (prevents false positive merges)."""

    test_functions: List[str]  # All test function names
    unique_test_functions: Set[str]  # Functions unique to this file
    domain_keywords: Set[str]  # Resilience, scalability, performance, etc.
    system_goals: Set[str]  # What system property being validated
    metrics_measured: Set[str]  # throughput, latency, memory, etc.
    test_layers: Set[str]  # unit, integration, stress, load, etc.


def extract_behavior_signature(filepath: Path) -> BehaviorSignature:
    """
    Deep analysis of test behavior (not just structure).

    This is the CRITICAL v4 layer that prevents over-merging.
    """
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

        # Exception types (raise ExceptionType, pytest.raises(ExceptionType))
        exception_types = set()
        raise_patterns = re.findall(r"raise\s+(\w+)", content)
        raises_patterns = re.findall(r'pytest\.raises\(["\']?(\w+)', content)
        with_patterns = re.findall(r'with\s+pytest\.raises\(["\']?(\w+)', content)
        exception_types.update(raise_patterns + raises_patterns + with_patterns)

        # Retry patterns
        retry_patterns = set()
        retry_keywords = [
            "retry",
            "backoff",
            "circuit_breaker",
            "exponential_backoff",
            "RetryPolicy",
        ]
        for keyword in retry_keywords:
            if re.search(rf"\b{keyword}\b", content, re.IGNORECASE):
                retry_patterns.add(keyword)

        # Timeout thresholds
        timeout_thresholds = []
        timeout_matches = re.findall(r"timeout\s*=\s*([\d.]+)", content, re.IGNORECASE)
        sleep_matches = re.findall(r"(?:asyncio\.)?sleep\s*\(\s*([\d.]+)", content)
        timeout_thresholds = [float(x) for x in timeout_matches + sleep_matches]

        # Failure triggers
        failure_triggers = set()
        trigger_patterns = [
            r"(?:mock|side_effect)\s*=\s*(\w+)",
            r'patch\(["\']([^"\']+)["\']',
            r"MagicMock\([^)]*side_effect",
        ]
        for pattern in trigger_patterns:
            matches = re.findall(pattern, content)
            failure_triggers.update(matches)

        # Mock strategies
        mock_strategies = set()
        if "side_effect" in content:
            mock_strategies.add("side_effect")
        if "return_value" in content:
            mock_strategies.add("return_value")
        if "side_effect=Exception" in content or "side_effect=RuntimeError" in content:
            mock_strategies.add("exception_simulation")

        # Assertion depth (count nested asserts)
        assertion_depth = len(re.findall(r"assert\s+", content))

        # State mutations
        state_mutations = set()
        mutation_patterns = [
            r"\.clear\(\)",
            r"\.reset\(\)",
            r"\.update\(",
            r"global\s+(\w+)",
            r"self\.(\w+)\s*=",
        ]
        for pattern in mutation_patterns:
            matches = re.findall(pattern, content)
            state_mutations.update(matches)

        return BehaviorSignature(
            exception_types=exception_types,
            retry_patterns=retry_patterns,
            timeout_thresholds=timeout_thresholds,
            failure_triggers=failure_triggers,
            mock_strategies=mock_strategies,
            assertion_depth=assertion_depth,
            state_mutations=state_mutations,
        )

    except Exception as e:
        print(f"Error analyzing {filepath}: {e}")
        return BehaviorSignature(set(), set(), [], set(), set(), 0, set())


def extract_intent_signature(filepath: Path) -> IntentSignature:
    """
    v4.1: Extract test intent and domain (prevents false positive semantic merges).

    This addresses the "adversarial vs concurrency" case where semantic similarity
    was high but intent (resilience vs scalability) was fundamentally different.
    """
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

        # Extract test function names
        test_functions = re.findall(r"def\s+(test_\w+)", content)

        # Domain keywords - signals of different system goals
        domain_keywords = set()
        domain_signals = {
            "resilience": [
                "backpressure",
                "overload",
                "resilience",
                "fault",
                "recovery",
                "circuit_breaker",
            ],
            "scalability": [
                "concurrent",
                "scalability",
                "contention",
                "lock",
                "queue",
                "throughput",
            ],
            "performance": [
                "latency",
                "performance",
                "benchmark",
                "timing",
                "speed",
                "optimization",
            ],
            "correctness": [
                "correctness",
                "integrity",
                "validation",
                "consistency",
                "accuracy",
            ],
            "security": ["security", "auth", "injection", "sanitize", "validate_input"],
            "memory": ["memory", "leak", "cleanup", "gc", "garbage", "heap"],
        }
        for domain, keywords in domain_signals.items():
            for kw in keywords:
                if re.search(rf"\b{kw}\b", content, re.IGNORECASE):
                    domain_keywords.add(domain)

        # System goals - what property is being validated
        system_goals = set()
        goal_patterns = {
            "prevent_failure": ["prevent", "avoid", "protect", "guard", "shield"],
            "measure_performance": ["measure", "benchmark", "profile", "monitor"],
            "validate_correctness": ["verify", "validate", "assert", "check"],
            "test_limits": ["limit", "boundary", "edge_case", "extreme", "stress"],
            "ensure_cleanup": ["cleanup", "remove", "delete", "clear", "reset"],
        }
        for goal, patterns in goal_patterns.items():
            for p in patterns:
                if re.search(rf"\b{p}\b", content, re.IGNORECASE):
                    system_goals.add(goal)

        # Metrics measured
        metrics_measured = set()
        metric_patterns = {
            "throughput": ["throughput", "ops_per_sec", "requests_per_sec"],
            "latency": ["latency", "response_time", "duration", "elapsed"],
            "memory_usage": ["memory", "heap_size", "rss", "allocated"],
            "error_rate": ["error_rate", "failure_rate", "success_rate"],
            "queue_depth": ["queue_size", "queue_depth", "backlog", "pending"],
        }
        for metric, patterns in metric_patterns.items():
            for p in patterns:
                if re.search(rf"\b{p}\b", content, re.IGNORECASE):
                    metrics_measured.add(metric)

        # Test layers
        test_layers = set()
        if "stress" in filepath.name.lower() or "stress" in content.lower():
            test_layers.add("stress")
        if "load" in filepath.name.lower() or "load_test" in content.lower():
            test_layers.add("load")
        if "unit" in str(filepath):
            test_layers.add("unit")
        if "integration" in str(filepath):
            test_layers.add("integration")

        return IntentSignature(
            test_functions=test_functions,
            unique_test_functions=set(),  # Computed later in comparison
            domain_keywords=domain_keywords,
            system_goals=system_goals,
            metrics_measured=metrics_measured,
            test_layers=test_layers,
        )

    except Exception as e:
        print(f"Error extracting intent from {filepath}: {e}")
        return IntentSignature([], set(), set(), set(), set(), set())


def compute_intent_divergence(
    intent1: IntentSignature, intent2: IntentSignature
) -> Dict[str, any]:
    """
    v4.1: Compute intent divergence - prevents false positive semantic merges.

    Returns intent divergence score and decision guidance.
    """
    divergences = []
    confidence_score = 100  # Start at 100, subtract for each divergence

    # 1. Unique test functions (CRITICAL - one file has tests other doesn't)
    unique_to_1 = set(intent1.test_functions) - set(intent2.test_functions)
    unique_to_2 = set(intent2.test_functions) - set(intent1.test_functions)

    if unique_to_1 or unique_to_2:
        total_unique = len(unique_to_1) + len(unique_to_2)
        total_funcs = len(set(intent1.test_functions) | set(intent2.test_functions))
        uniqueness_ratio = total_unique / total_funcs if total_funcs > 0 else 0

        if uniqueness_ratio > 0.3:  # >30% unique tests = different coverage
            divergences.append(
                {
                    "type": "unique_test_coverage",
                    "severity": "HIGH",
                    "details": f"{len(unique_to_1)} unique in file1, {len(unique_to_2)} unique in file2",
                    "reason": "Significant non-overlapping test coverage",
                }
            )
            confidence_score -= 40
        elif uniqueness_ratio > 0.1:  # 10-30% unique = review needed
            divergences.append(
                {
                    "type": "partial_unique_coverage",
                    "severity": "MEDIUM",
                    "details": f"{len(unique_to_1)} unique in file1, {len(unique_to_2)} unique in file2",
                    "reason": "Some unique test coverage - review before merge",
                }
            )
            confidence_score -= 20

    # 2. Domain keyword divergence (HIGH - different system goals)
    domain_diff = intent1.domain_keywords.symmetric_difference(intent2.domain_keywords)
    if domain_diff:
        # Check for fundamentally different domains
        opposing_domains = [
            ({"resilience", "memory"}, {"scalability", "performance"}),
            ({"security"}, {"performance"}),
            ({"correctness"}, {"performance"}),
        ]

        for set1, set2 in opposing_domains:
            if (intent1.domain_keywords & set1 and intent2.domain_keywords & set2) or (
                intent1.domain_keywords & set2 and intent2.domain_keywords & set1
            ):
                divergences.append(
                    {
                        "type": "opposing_domains",
                        "severity": "HIGH",
                        "details": f"File1: {intent1.domain_keywords}, File2: {intent2.domain_keywords}",
                        "reason": f"Different system domains detected: {domain_diff}",
                    }
                )
                confidence_score -= 35
                break
        else:
            # Just different, not opposing
            if len(domain_diff) >= 2:
                divergences.append(
                    {
                        "type": "domain_divergence",
                        "severity": "MEDIUM",
                        "details": f"Different domains: {domain_diff}",
                        "reason": "Tests focus on different aspects of system",
                    }
                )
                confidence_score -= 15

    # 3. Metrics divergence (MEDIUM - measuring different things)
    metrics_diff = intent1.metrics_measured.symmetric_difference(
        intent2.metrics_measured
    )
    if metrics_diff:
        divergences.append(
            {
                "type": "different_metrics",
                "severity": "MEDIUM",
                "details": f"File1 measures: {intent1.metrics_measured}, File2 measures: {intent2.metrics_measured}",
                "reason": "Different success metrics - may test different behaviors",
            }
        )
        confidence_score -= 10

    # 4. System goals divergence (MEDIUM - different validation intent)
    goals_diff = intent1.system_goals.symmetric_difference(intent2.system_goals)
    if goals_diff:
        divergences.append(
            {
                "type": "different_goals",
                "severity": "MEDIUM",
                "details": f"File1 goals: {intent1.system_goals}, File2 goals: {intent2.system_goals}",
                "reason": "Different validation objectives",
            }
        )
        confidence_score -= 10

    # Decision based on confidence score
    if confidence_score >= 80:
        decision = "SAFE_MERGE"
        reason = f"High confidence ({confidence_score}/100): intents aligned"
    elif confidence_score >= 50:
        decision = "MERGE_WITH_REVIEW"
        reason = f"Medium confidence ({confidence_score}/100): minor intent divergence"
    elif confidence_score >= 20:
        decision = "KEEP_BOTH"
        reason = (
            f"Low confidence ({confidence_score}/100): significant intent divergence"
        )
    else:
        decision = "KEEP_BOTH"
        reason = f"Very low confidence ({confidence_score}/100): fundamentally different tests"

    return {
        "divergences": divergences,
        "confidence_score": confidence_score,
        "decision": decision,
        "reason": reason,
        "unique_tests_file1": list(unique_to_1),
        "unique_tests_file2": list(unique_to_2),
    }


def compute_behavior_divergence(
    sig1: BehaviorSignature, sig2: BehaviorSignature
) -> Dict[str, any]:
    """
    Compute how different two tests are BEHAVIORALLY.

    Returns divergence report with decision.
    """
    divergences = []

    # 1. Exception type divergence (CRITICAL)
    exc_diff = sig1.exception_types.symmetric_difference(sig2.exception_types)
    if exc_diff:
        divergences.append(
            {
                "type": "exception_types",
                "severity": "HIGH",
                "details": f"Different exceptions: {exc_diff}",
                "reason": "Tests verify different error paths",
            }
        )

    # 2. Timeout divergence (CRITICAL)
    if sig1.timeout_thresholds and sig2.timeout_thresholds:
        # Different timeout values = different timing assumptions
        if set(sig1.timeout_thresholds) != set(sig2.timeout_thresholds):
            divergences.append(
                {
                    "type": "timeout_values",
                    "severity": "HIGH",
                    "details": f"Timeout thresholds differ: {sig1.timeout_thresholds} vs {sig2.timeout_thresholds}",
                    "reason": "Different timing conditions (race conditions, async behavior)",
                }
            )

    # 3. Retry pattern divergence (CRITICAL)
    retry_diff = sig1.retry_patterns.symmetric_difference(sig2.retry_patterns)
    if retry_diff:
        divergences.append(
            {
                "type": "retry_logic",
                "severity": "HIGH",
                "details": f"Different retry patterns: {retry_diff}",
                "reason": "One tests retry logic, other does not",
            }
        )

    # 4. Mock strategy divergence (MEDIUM)
    mock_diff = sig1.mock_strategies.symmetric_difference(sig2.mock_strategies)
    if "exception_simulation" in mock_diff:
        divergences.append(
            {
                "type": "mock_strategy",
                "severity": "MEDIUM",
                "details": "One simulates failures, other does not",
                "reason": "Different failure simulation strategies",
            }
        )

    # 5. State mutation divergence (MEDIUM)
    state_diff = sig1.state_mutations.symmetric_difference(sig2.state_mutations)
    if state_diff:
        divergences.append(
            {
                "type": "state_mutation",
                "severity": "MEDIUM",
                "details": f"Different state changes: {state_diff}",
                "reason": "Tests modify different system state",
            }
        )

    # Decision logic
    high_severity_count = sum(1 for d in divergences if d["severity"] == "HIGH")
    medium_severity_count = sum(1 for d in divergences if d["severity"] == "MEDIUM")

    if high_severity_count >= 1:
        decision = "KEEP_BOTH"
        reason = f"HIGH severity divergence: {divergences[0]['reason']}"
    elif medium_severity_count >= 2:
        decision = "KEEP_BOTH"
        reason = "Multiple MEDIUM severity divergences"
    elif medium_severity_count == 1:
        decision = "MERGE_WITH_REVIEW"
        reason = "Minor divergence - merge with careful review"
    else:
        decision = "SAFE_MERGE"
        reason = "Behaviorally identical"

    return {
        "divergence_count": len(divergences),
        "high_severity_count": high_severity_count,
        "medium_severity_count": medium_severity_count,
        "divergences": divergences,
        "decision": decision,
        "reason": reason,
    }


def check_pair(filepath1: Path, filepath2: Path) -> Dict:
    """
    Check two specific files for behavior + intent divergence.

    v4.1: Now includes intent divergence detection to prevent false positive merges.
    """
    print(f"\n{'='*80}")
    print("v4.1 BEHAVIOR + INTENT DIVERGENCE CHECK")
    print(f"{'='*80}")
    print(f"  File 1: {filepath1.name}")
    print(f"  File 2: {filepath2.name}")

    # v4: Behavior layer
    sig1 = extract_behavior_signature(filepath1)
    sig2 = extract_behavior_signature(filepath2)
    behavior_result = compute_behavior_divergence(sig1, sig2)

    # v4.1: Intent layer
    intent1 = extract_intent_signature(filepath1)
    intent2 = extract_intent_signature(filepath2)
    intent_result = compute_intent_divergence(intent1, intent2)

    # Combined scoring (v4.1 enhancement)
    behavior_confidence = 100 - (
        behavior_result["high_severity_count"] * 40
        + behavior_result["medium_severity_count"] * 15
    )
    intent_confidence = intent_result["confidence_score"]

    # Weight: Intent matters more for merge decisions (60/40 split)
    combined_confidence = (intent_confidence * 0.6) + (behavior_confidence * 0.4)

    # Combined decision logic
    all_divergences = behavior_result["divergences"] + intent_result["divergences"]
    high_severity = behavior_result["high_severity_count"] + sum(
        1 for d in intent_result["divergences"] if d["severity"] == "HIGH"
    )

    # v4.1: Check for opposing domains (from adversarial/concurrency lesson)
    opposing_detected = any(
        d["type"] == "opposing_domains" for d in intent_result["divergences"]
    )
    unique_coverage_high = any(
        d["type"] == "unique_test_coverage" and d["severity"] == "HIGH"
        for d in intent_result["divergences"]
    )

    if opposing_detected or unique_coverage_high:
        final_decision = "KEEP_BOTH"
        final_reason = f"v4.1: Intent divergence detected (confidence: {combined_confidence:.0f}/100)"
    elif high_severity >= 1:
        final_decision = "KEEP_BOTH"
        final_reason = f"HIGH severity divergence: {all_divergences[0]['reason']}"
    elif combined_confidence >= 80:
        final_decision = "SAFE_MERGE"
        final_reason = f"High confidence ({combined_confidence:.0f}/100): safe to merge"
    elif combined_confidence >= 50:
        final_decision = "MERGE_WITH_REVIEW"
        final_reason = (
            f"Medium confidence ({combined_confidence:.0f}/100): review recommended"
        )
    else:
        final_decision = "KEEP_BOTH"
        final_reason = (
            f"Low confidence ({combined_confidence:.0f}/100): keep both files"
        )

    print(f"\n  Behavior Confidence: {behavior_confidence}/100")
    print(f"  Intent Confidence: {intent_confidence}/100")
    print(f"  Combined Score: {combined_confidence:.0f}/100")
    print(f"\n  Result: {final_decision}")
    print(f"  Reason: {final_reason}")

    if all_divergences:
        print(f"\n  All Divergences ({len(all_divergences)}):")
        for div in all_divergences:
            print(f"    [{div['severity']}] {div['type']}: {div['reason']}")

        # Show unique tests if any
        if intent_result.get("unique_tests_file1"):
            print(f"\n    Unique to {filepath1.name}:")
            for test in intent_result["unique_tests_file1"][:5]:
                print(f"      - {test}")
        if intent_result.get("unique_tests_file2"):
            print(f"    Unique to {filepath2.name}:")
            for test in intent_result["unique_tests_file2"][:5]:
                print(f"      - {test}")

    return {
        "decision": final_decision,
        "reason": final_reason,
        "combined_confidence": combined_confidence,
        "behavior_confidence": behavior_confidence,
        "intent_confidence": intent_confidence,
        "divergences": all_divergences,
        "unique_tests_file1": intent_result.get("unique_tests_file1", []),
        "unique_tests_file2": intent_result.get("unique_tests_file2", []),
    }


def batch_check(overlap_report_path: Path) -> Dict:
    """Check all semantic overlap candidates for behavior divergence."""
    print("=" * 80)
    print("BEHAVIOR DIVERGENCE CHECK - BATCH MODE")
    print("=" * 80)

    with open(overlap_report_path) as f:
        report = json.load(f)

    results = {"safe_to_merge": [], "keep_both": [], "merge_with_review": []}

    for cluster in report.get("clusters", []):
        keeper_path = Path(cluster["keeper"]["filepath"])

        for variant in cluster.get("variants", []):
            variant_path = Path(variant["filepath"])

            if not keeper_path.exists() or not variant_path.exists():
                continue

            result = check_pair(keeper_path, variant_path)

            entry = {
                "keeper": str(keeper_path),
                "variant": str(variant_path),
                "decision": result["decision"],
                "divergences": result["divergences"],
            }

            if result["decision"] == "SAFE_MERGE":
                results["safe_to_merge"].append(entry)
            elif result["decision"] == "KEEP_BOTH":
                results["keep_both"].append(entry)
            else:
                results["merge_with_review"].append(entry)

    # Print summary
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print(f"\nSafe to merge: {len(results['safe_to_merge'])}")
    print(f"Keep both (divergent): {len(results['keep_both'])}")
    print(f"Merge with review: {len(results['merge_with_review'])}")

    if results["keep_both"]:
        print("\n[!] HIGH PRIORITY - These tests MUST NOT be merged:")
        for entry in results["keep_both"]:
            print(f"  - {Path(entry['variant']).name}")
            print(
                f"    Reason: {entry['divergences'][0]['reason'] if entry['divergences'] else 'Behavior divergence'}"
            )

    # Save report
    output_path = "behavior_divergence_report.json"
    with open(output_path, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\nFull report saved to: {output_path}")

    return results


def main():
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python behavior_divergence_checker.py <file1> <file2>")
        print(
            "  python behavior_divergence_checker.py --batch semantic_overlap_report.json"
        )
        sys.exit(2)

    if sys.argv[1] == "--batch":
        report_path = (
            Path(sys.argv[2])
            if len(sys.argv) > 2
            else Path("semantic_overlap_report.json")
        )
        results = batch_check(report_path)

        # Exit code based on results
        if results["keep_both"]:
            print("\n[!] BEHAVIOR DIVERGENCE DETECTED - Review required")
            sys.exit(1)
        else:
            print("\n[✓] All candidates safe to merge")
            sys.exit(0)
    else:
        # Single pair check
        file1 = Path(sys.argv[1])
        file2 = Path(sys.argv[2])

        if not file1.exists() or not file2.exists():
            print("Error: One or both files not found")
            sys.exit(2)

        result = check_pair(file1, file2)

        if result["decision"] == "KEEP_BOTH":
            sys.exit(1)
        elif result["decision"] == "SAFE_MERGE":
            sys.exit(0)
        else:
            sys.exit(2)


if __name__ == "__main__":
    main()

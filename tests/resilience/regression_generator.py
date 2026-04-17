"""Regression Test Generator.

Automatically generates deterministic regression tests from discovered failures.
Converts failure clusters into permanent test cases.
"""
import re
import time
from dataclasses import dataclass
from typing import List, Dict, Optional, Set
from pathlib import Path
from datetime import datetime

from tests.resilience.classifier import FailureClassification, FailureSignal
from tests.resilience.report import FailureCluster


@dataclass
class RegressionTest:
    """Generated regression test."""
    test_id: str
    test_name: str
    description: str
    signals: List[FailureSignal]
    payload: Dict
    expected_statuses: List[int]
    invariants_to_check: List[str]
    source_failure: str
    generated_at: str
    
    def to_code(self) -> str:
        """Generate Python test code."""
        signal_names = [s.name for s in self.signals]
        safe_name = re.sub(r'[^\w]', '_', self.test_name)
        
        payload_str = str(self.payload).replace("'", '"')
        invariants_str = str(self.invariants_to_check)
        
        code = f'''"""
Regression test auto-generated from failure cluster.

Source: {self.source_failure}
Detected signals: {', '.join(signal_names)}
Generated: {self.generated_at}
"""
import pytest


@pytest.mark.regression
@pytest.mark.chaos
@pytest.mark.e2e
async def test_regression_{safe_name}(golden_path_client):
    """
    {self.description}
    
    This test was automatically generated to prevent regression of
    a previously detected failure pattern.
    """
    response = await golden_path_client.post(
        "/api/v1/campaigns/generate",
        json={payload_str},
        headers={{"x-test-token": "test"}}
    )
    
    # Expected outcomes (system should not crash)
    assert response.status_code in {self.expected_statuses}, (
        f"Unexpected status {{response.status_code}}. "
        f"Detected signals: {', '.join(signal_names)}"
    )
    
    # If success, verify invariants still hold
    if response.status_code == 200:
        data = response.json()
        invariants = {invariants_str}
        
        for invariant in invariants:
            if "budget" in invariant:
                assert data.get("budget", 0) >= 0, "Budget invariant violated"
            elif "cultural_score" in invariant:
                score = data.get("cultural_score", 0.5)
                assert 0 <= score <= 1, "Cultural score invariant violated"
            elif "roi" in invariant:
                assert data.get("expected_roi", 0) >= 0, "ROI invariant violated"
'''
        return code


class RegressionGenerator:
    """Generate regression tests from failure classifications."""
    
    def __init__(self, output_dir: str = "tests/chaos/regression"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self._generated_tests: Set[str] = set()
    
    def generate_from_classification(
        self,
        classification: FailureClassification,
        payload: Optional[Dict] = None
    ) -> Optional[RegressionTest]:
        """Generate regression test from a single failure classification."""
        # Skip if no signals
        if not classification.signals:
            return None
        
        # Create unique test ID
        test_id = self._create_test_id(classification)
        
        # Skip if already generated
        if test_id in self._generated_tests:
            return None
        
        self._generated_tests.add(test_id)
        
        # Build test name
        test_name = self._build_test_name(classification)
        
        # Build description
        description = self._build_description(classification)
        
        # Determine expected statuses
        expected_statuses = self._determine_expected_statuses(classification)
        
        # Determine invariants to check
        invariants = classification.invariants_broken or []
        
        return RegressionTest(
            test_id=test_id,
            test_name=test_name,
            description=description,
            signals=classification.signals,
            payload=payload or self._default_payload(),
            expected_statuses=expected_statuses,
            invariants_to_check=invariants,
            source_failure=classification.root_cause,
            generated_at=datetime.now().isoformat()
        )
    
    def generate_from_cluster(
        self,
        cluster: FailureCluster,
        payload: Optional[Dict] = None
    ) -> Optional[RegressionTest]:
        """Generate regression test from a failure cluster."""
        if cluster.count < 2:  # Need at least 2 occurrences
            return None
        
        test_id = f"cluster_{re.sub(r'[^\w]', '_', cluster.signature)[:50]}"
        
        if test_id in self._generated_tests:
            return None
        
        self._generated_tests.add(test_id)
        
        # Parse signature for signals
        signals = self._parse_cluster_signals(cluster.signature)
        
        return RegressionTest(
            test_id=test_id,
            test_name=f"recurring_{test_id}",
            description=f"Recurring failure pattern seen {cluster.count} times: {cluster.signature}",
            signals=signals,
            payload=payload or self._default_payload(),
            expected_statuses=[200, 503],
            invariants_to_check=[],
            source_failure=cluster.signature,
            generated_at=datetime.now().isoformat()
        )
    
    def generate_batch(
        self,
        classifications: List[FailureClassification],
        clusters: List[FailureCluster],
        output_file: Optional[str] = None
    ) -> List[str]:
        """Generate multiple regression tests and save to file."""
        tests = []
        
        # Generate from individual classifications
        for classification in classifications:
            test = self.generate_from_classification(classification)
            if test:
                tests.append(test)
        
        # Generate from clusters
        for cluster in clusters:
            test = self.generate_from_cluster(cluster)
            if test:
                tests.append(test)
        
        # Save to file
        if output_file:
            self._save_tests(tests, output_file)
        
        return [t.test_id for t in tests]
    
    def _create_test_id(self, classification: FailureClassification) -> str:
        """Create unique test ID from classification."""
        signals_str = "_".join(sorted(s.name for s in classification.signals))
        root = re.sub(r'[^\w]', '_', classification.root_cause)
        return f"{root}_{signals_str}_{int(time.time()) % 10000}"
    
    def _build_test_name(self, classification: FailureClassification) -> str:
        """Build human-readable test name."""
        root = classification.root_cause.replace('.', '_')
        primary_signal = classification.signals[0].name.lower() if classification.signals else "unknown"
        return f"{root}_{primary_signal}"
    
    def _build_description(self, classification: FailureClassification) -> str:
        """Build test description."""
        parts = [f"Failure originated in {classification.root_cause}"]
        
        if classification.signals:
            parts.append(f"Detected signals: {', '.join(s.name for s in classification.signals)}")
        
        if classification.cascade_path:
            parts.append(f"Cascade path: {' -> '.join(classification.cascade_path)}")
        
        return ". ".join(parts)
    
    def _determine_expected_statuses(self, classification: FailureClassification) -> List[int]:
        """Determine acceptable HTTP status codes."""
        # Default: 200 (success) or 503 (graceful degradation)
        statuses = [200, 503]
        
        # Add 504 for timeout scenarios
        if FailureSignal.TIMEOUT in classification.signals:
            statuses.append(504)
        
        # Add 429 for rate limiting scenarios
        if FailureSignal.THUNDERING_HERD in classification.signals:
            statuses.append(429)
        
        # Always expect NOT 500 (system crash)
        # This is implicitly enforced by only listing acceptable codes
        
        return list(set(statuses))
    
    def _default_payload(self) -> Dict:
        """Default test payload."""
        return {
            "city": "jaipur",
            "business_type": "fashion",
            "festival": "diwali",
            "budget": 50000,
            "languages": ["hindi"],
            "channels": ["whatsapp"]
        }
    
    def _parse_cluster_signals(self, signature: str) -> List[FailureSignal]:
        """Parse failure signals from cluster signature."""
        signals = []
        
        signal_keywords = {
            "timeout": FailureSignal.TIMEOUT,
            "cascade": FailureSignal.CASCADE,
            "retry": FailureSignal.RETRY_STORM,
            "invariant": FailureSignal.INVARIANT_BREACH,
            "partial": FailureSignal.PARTIAL_COMMIT,
            "deadlock": FailureSignal.DEADLOCK,
            "resource": FailureSignal.RESOURCE_STARVATION
        }
        
        for keyword, signal in signal_keywords.items():
            if keyword in signature.lower():
                signals.append(signal)
        
        return signals
    
    def _save_tests(self, tests: List[RegressionTest], filename: str):
        """Save generated tests to Python file."""
        filepath = self.output_dir / filename
        
        header = f'''"""
Auto-generated regression tests from chaos analysis.

Generated: {datetime.now().isoformat()}
Total tests: {len(tests)}
"""
'''
        
        test_codes = [t.to_code() for t in tests]
        
        content = header + "\n\n" + "\n\n".join(test_codes)
        
        with open(filepath, 'w') as f:
            f.write(content)
    
    def get_generated_test_ids(self) -> Set[str]:
        """Get set of already generated test IDs."""
        return self._generated_tests.copy()


def generate_regression_tests(
    classifications: List[FailureClassification],
    clusters: List[FailureCluster],
    output_file: str = "generated_regression_tests.py"
) -> List[str]:
    """Convenience function to generate regression tests."""
    generator = RegressionGenerator()
    return generator.generate_batch(classifications, clusters, output_file)


# Global generator instance
_generator: Optional[RegressionGenerator] = None


def get_regression_generator(output_dir: str = "tests/chaos/regression") -> RegressionGenerator:
    """Get or create global regression generator."""
    global _generator
    if _generator is None:
        _generator = RegressionGenerator(output_dir)
    return _generator

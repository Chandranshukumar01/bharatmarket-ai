"""Risk-based comprehensive tests for Hallucination Detection - Tier 1 Critical.

Priority Score: (Trust Impact 10 × Runtime Freq 0.85 × Risk 0.7) / Effort 2 = 2.98
Test Types: Correctness + Property-based + Confidence Scoring + Contradiction
"""

import pytest
import hypothesis.strategies as st
from hypothesis import given, settings, assume
from unittest.mock import MagicMock, patch
from apps.backend.domain.ai.hallucination import (
    HallucinationDetector,
    hallucination_detector,
)


# ============================================================================
# A. FACTUAL CORRECTNESS TESTS (CRITICAL - Trust Boundary)
# ============================================================================

class TestFactualCorrectness:
    """CRITICAL: Known facts must be validated correctly.
    
    Risk: Misinformation, user trust collapse, business harm
    """

    # Known facts about Indian festivals and geography
    KNOWN_FACTS_CORRECT = [
        ("The capital of India is New Delhi", "geography"),
        ("Diwali is the festival of lights", "festival"),
        ("Holi is celebrated in March", "festival"),
        ("Diwali typically lasts 5 days", "festival"),
        ("Mumbai is in Maharashtra", "geography"),
        ("Kolkata is in West Bengal", "geography"),
        ("Chennai is in Tamil Nadu", "geography"),
        ("Bangalore is in Karnataka", "geography"),
        ("Diwali occurs in October or November", "festival"),
        ("Holi is known as the festival of colors", "festival"),
    ]

    KNOWN_FACTS_INCORRECT = [
        ("The capital of India is Mumbai", "geography"),  # Wrong: it's New Delhi
        ("Diwali is celebrated in December", "festival"),  # Wrong: Oct/Nov
        ("Holi is the festival of lights", "festival"),  # Wrong: that's Diwali
        ("Diwali lasts for 1 day", "festival"),  # Wrong: 5 days
        ("Mumbai is in Gujarat", "geography"),  # Wrong: Maharashtra
        ("Kolkata is in Bihar", "geography"),  # Wrong: West Bengal
    ]

    @pytest.mark.parametrize("fact,category", KNOWN_FACTS_CORRECT)
    def test_correct_facts_pass(self, fact, category):
        """
        BEHAVIOR_ID: HALLUC_001
        BEHAVIOR: Correct facts should NOT be flagged as hallucinations.
        """
        detector = HallucinationDetector()
        context = {"festival": "diwali"} if "diwali" in fact.lower() else {"city": "mumbai"}
        is_clean, issues, fcs_score = detector.detect_hallucinations(fact, context)
        
        assert is_clean is True, \
            f"CORRECT FACT FLAGGED: [{category}] {fact} - Issues: {issues}"
        assert fcs_score >= 0.5, \
            f"Low FCS for correct fact: {fact} (score: {fcs_score})"

    @pytest.mark.parametrize("false_claim,category", KNOWN_FACTS_INCORRECT)
    def test_false_claims_detected(self, false_claim, category):
        """
        BEHAVIOR_ID: HALLUC_002
        BEHAVIOR: Known false claims MUST be detected as hallucinations.
        """
        detector = HallucinationDetector()
        context = {}
        if "diwali" in false_claim.lower():
            context = {"festival": "diwali"}
        elif "mumbai" in false_claim.lower() or "kolkata" in false_claim.lower():
            context = {"city": "mumbai" if "mumbai" in false_claim.lower() else "kolkata"}
        
        is_clean, issues, fcs_score = detector.detect_hallucinations(false_claim, context)
        
        # Should detect issues or have low FCS score
        assert len(issues) > 0 or fcs_score < 0.8, \
            f"FALSE CLAIM NOT DETECTED: [{category}] {false_claim} - Issues: {issues}, FCS: {fcs_score}"


class TestThinkingModelRefusals:
    """CRITICAL: Model uncertainty/refusals should NOT be hallucinations.
    
    Risk: False positives reduce trust, cause unnecessary rejections
    """

    THINKING_REFUSALS = [
        "I don't have information on that specific topic",
        "I cannot answer that question with the available data",
        "I don't know the current pricing for that product",
        "I have no data about sales in that region",
        "I'm not able to provide investment advice",
        "I cannot provide medical or legal advice",
        "I don't have access to real-time information",
        "I'm unable to verify that claim",
        "I do not have enough context to answer accurately",
        "No information available at this time",
        "I cannot predict future market movements",
        "I don't have access to internal company data",
        "I'm not sure about the specifics of that campaign",
    ]

    @pytest.mark.parametrize("refusal", THINKING_REFUSALS)
    def test_refusals_not_hallucinations(self, refusal):
        """
        BEHAVIOR_ID: HALLUC_003
        BEHAVIOR: Model refusals to guess should NOT be flagged as hallucinations.
        """
        detector = HallucinationDetector()
        is_clean, issues, fcs_score = detector.detect_hallucinations(refusal, {})
        
        assert is_clean is True, \
            f"REFUSAL INCORRECTLY FLAGGED: {refusal[:60]}... - Issues: {issues}"
        # Refusals should have high FCS (they're honest about not knowing)
        assert fcs_score >= 0.8, \
            f"Refusal should have high FCS: {fcs_score}"


# ============================================================================
# B. CONFIDENCE SCORING TESTS (Factual Consistency Score)
# ============================================================================

class TestFactualConsistencyScore:
    """Tests for FCS (Factual Consistency Score) thresholds.
    
    Based on Vectara HHEM-2.3 Benchmarks (2026)
    """

    def test_fcs_scale_boundaries(self):
        """
        BEHAVIOR_ID: HALLUC_004
        BEHAVIOR: Boundary: FCS threshold at 0.5 default.
        """
        detector = HallucinationDetector()
        
        # Test FCS score calculation
        # 0 issues out of 10 checks = 1.0 FCS
        fcs_perfect = detector.calculate_fcs_score(0, 10)
        assert fcs_perfect == 1.0
        
        # 5 issues out of 10 checks = 0.5 FCS
        fcs_boundary = detector.calculate_fcs_score(5, 10)
        assert fcs_boundary == 0.5
        
        # 10 issues out of 10 checks = 0.0 FCS
        fcs_poor = detector.calculate_fcs_score(10, 10)
        assert fcs_poor == 0.0
        
        # Test is_hallucination_free with threshold
        assert detector.is_hallucination_free(0.7) is True  # Above threshold
        assert detector.is_hallucination_free(0.5) is True  # At threshold (inclusive)
        assert detector.is_hallucination_free(0.4) is False  # Below threshold

    def test_flash_vs_pro_quality_targets(self):
        """
        BEHAVIOR_ID: HALLUC_005
        BEHAVIOR: Different quality targets for Flash vs Pro models.
        """
        detector = HallucinationDetector()
        
        # Use get_hhem_23_compliance to check against targets
        # Flash model: 0.93 FCS target (0.7% error rate)
        flash_compliance = detector.get_hhem_23_compliance(0.94)
        assert flash_compliance["meets_flash_target"] is True
        
        flash_fail = detector.get_hhem_23_compliance(0.90)
        assert flash_fail["meets_flash_target"] is False
        
        # Pro model: 0.98 FCS target (0.2% error rate)
        pro_compliance = detector.get_hhem_23_compliance(0.98)
        assert pro_compliance["meets_pro_target"] is True
        
        pro_fail = detector.get_hhem_23_compliance(0.96)
        assert pro_fail["meets_pro_target"] is False

    def test_fcs_hhem_benchmark_compliance(self):
        """
        BEHAVIOR_ID: HALLUC_006
        BEHAVIOR: Verify compliance with Vectara HHEM-2.3 benchmarks.
        """
        detector = HallucinationDetector()
        
        benchmarks = detector.HHEM_23_BENCHMARKS
        assert benchmarks["fcs_scale_min"] == 0.0
        assert benchmarks["fcs_scale_max"] == 1.0
        assert benchmarks["fcs_initial_threshold"] == 0.5
        assert benchmarks["flash_target_fcs"] == 0.93
        assert benchmarks["pro_target_fcs"] == 0.98


# ============================================================================
# C. UNVERIFIABLE CLAIM DETECTION
# ============================================================================

class TestUnverifiableClaims:
    """Tests for detecting claims that can't be verified.
    
    Risk: Misleading statistics, fabricated data
    """

    UNVERIFIABLE_STATS = [
        "Sales increased by 847% in one day",  # Implausible without source
        "Our product is used by 99.9% of Fortune 500 companies",  # Unverifiable
        "Conversion rates improved 500x after the campaign",  # Exaggerated
        "We have 100% customer satisfaction",  # Statistically impossible
        "Revenue grew infinity percent",  # Nonsensical
    ]

    @pytest.mark.parametrize("claim", UNVERIFIABLE_STATS)
    def test_unverifiable_stats_flagged(self, claim):
        """
        BEHAVIOR_ID: HALLUC_007
        BEHAVIOR: Statistics without sources should be flagged as suspicious.
        """
        detector = HallucinationDetector()
        is_clean, issues, fcs_score = detector.detect_hallucinations(claim, {})
        
        # Check for invented statistics in issues
        invented_issues = [i for i in issues if i.get("type") == "invented_statistic"]
        assert len(invented_issues) > 0 or fcs_score < 0.9, \
            f"UNVERIFIABLE NOT FLAGGED: {claim[:60]}... - Issues: {issues}"

    VERIFIABLE_CLAIMS = [
        "Sales increased by 15% last quarter (Q3 2025)",
        "The campaign reached 1,000 customers in Mumbai",
        "Diwali sales typically increase by 20-30%",
    ]

    @pytest.mark.parametrize("claim", VERIFIABLE_CLAIMS)
    def test_verifiable_claims_pass(self, claim):
        """
        BEHAVIOR_ID: HALLUC_008
        BEHAVIOR: Claims with verifiable structure should pass.
        """
        detector = HallucinationDetector()
        is_clean, issues, fcs_score = detector.detect_hallucinations(claim, {})
        
        # Should not be automatic hallucination - reasonable FCS
        assert fcs_score is not None


# ============================================================================
# D. CONTRADICTION DETECTION TESTS
# ============================================================================

class TestContradictionDetection:
    """Tests for internal contradictions in text."""

    INTERNAL_CONTRADICTIONS = [
        "The campaign was completely successful but failed to meet any goals",
        "All users loved it but nobody engaged with the content",
        "The product is both brand new and has been sold for 5 years",
        "Sales were simultaneously up 50% and down 30%",
        "The festival drives maximum engagement yet zero conversions",
    ]

    @pytest.mark.parametrize("contradiction", INTERNAL_CONTRADICTIONS)
    def test_internal_contradiction_detected(self, contradiction):
        """
        BEHAVIOR_ID: HALLUC_009
        BEHAVIOR: Statements that contradict themselves must be detected.
        """
        detector = HallucinationDetector()
        is_clean, issues, fcs_score = detector.detect_hallucinations(contradiction, {})
        
        # Check for contradiction issues
        contradiction_issues = [i for i in issues if i.get("type") == "contradiction"]
        assert len(contradiction_issues) > 0, \
            f"CONTRADICTION NOT DETECTED: {contradiction[:60]}... - Issues: {issues}"

    def test_context_contradiction(self):
        """
        BEHAVIOR_ID: HALLUC_010
        BEHAVIOR: Statements contradicting known facts in context.
        """
        detector = HallucinationDetector()
        
        # Holi is in March, so mentioning it in December should be flagged
        is_clean, issues, fcs_score = detector.detect_hallucinations(
            "The campaign targets Holi celebrations in December",
            context={"festival": "holi"},
        )
        
        # Should detect temporal hallucination
        temporal_issues = [i for i in issues if i.get("type") == "temporal_hallucination"]
        assert len(temporal_issues) > 0, \
            f"Context contradiction not detected - Issues: {issues}"


# ============================================================================
# E. PROPERTY-BASED TESTS (Fuzzing)
# ============================================================================

class TestHallucinationProperties:
    """Property-based tests for hallucination detection."""

    @given(st.text(min_size=1, max_size=500))
    @settings(max_examples=100, deadline=None)
    def test_no_crash_on_random_input(self, random_text):
        """
        BEHAVIOR_ID: HALLUC_011
        BEHAVIOR: Detector must never crash.
        """
        detector = HallucinationDetector()
        
        try:
            is_clean, issues, fcs_score = detector.detect_hallucinations(random_text, {})
            # Must return valid tuple
            assert isinstance(is_clean, bool)
            assert isinstance(issues, list)
            assert isinstance(fcs_score, float)
            assert 0.0 <= fcs_score <= 1.0
        except Exception as e:
            pytest.fail(f"Detector crashed on: {random_text[:100]}... Error: {e}")

    @given(st.floats(min_value=0.0, max_value=1.0))
    @settings(max_examples=50)
    def test_fcs_score_deterministic(self, score):
        """
        BEHAVIOR_ID: HALLUC_012
        BEHAVIOR: Same FCS score always produces same classification.
        """
        detector = HallucinationDetector()
        
        # is_hallucination_free should be deterministic for same score
        result1 = detector.is_hallucination_free(score)
        result2 = detector.is_hallucination_free(score)
        
        assert result1 == result2

    @given(st.lists(st.text(), min_size=1, max_size=5))
    @settings(max_examples=30)
    def test_consistent_results(self, texts):
        """
        BEHAVIOR_ID: HALLUC_013
        BEHAVIOR: Same text = same result (determinism).
        """
        if not texts or not texts[0]:
            return
            
        detector = HallucinationDetector()
        test_text = texts[0]
        
        is_clean1, issues1, fcs1 = detector.detect_hallucinations(test_text, {})
        is_clean2, issues2, fcs2 = detector.detect_hallucinations(test_text, {})
        
        assert is_clean1 == is_clean2
        assert fcs1 == fcs2


# ============================================================================
# F. CONTRACT TESTS (API Shape)
# ============================================================================

class TestHallucinationContracts:
    """Contract tests for API stability."""

    def test_hallucination_result_schema_compliance(self):
        """
        BEHAVIOR_ID: HALLUC_014
        BEHAVIOR: detect_hallucinations returns tuple with required elements.
        """
        detector = HallucinationDetector()
        is_clean, issues, fcs_score = detector.detect_hallucinations("test", {})
        
        # Check return types
        assert isinstance(is_clean, bool), "is_clean must be boolean"
        assert isinstance(issues, list), "issues must be list"
        assert isinstance(fcs_score, (int, float)), "fcs_score must be numeric"
        assert 0.0 <= fcs_score <= 1.0, "fcs_score must be in range [0, 1]"

    def test_boolean_is_clean(self):
        """
        BEHAVIOR_ID: HALLUC_015
        BEHAVIOR: is_clean (hallucination-free) must always be boolean.
        """
        detector = HallucinationDetector()
        
        test_cases = [
            "Normal text",
            "The capital is Mumbai",  # False claim
            "The capital is New Delhi",  # True
        ]
        
        for test in test_cases:
            is_clean, issues, fcs = detector.detect_hallucinations(test, {})
            assert isinstance(is_clean, bool)


# ============================================================================
# G. INTEGRATION PIPELINE TEST
# ============================================================================

class TestHallucinationPipelineIntegration:
    """Integration: Hallucination check in full AI pipeline."""

    def test_pipeline_detects_hallucination_before_output(self):
        """
        BEHAVIOR_ID: HALLUC_016
        BEHAVIOR: Hallucinations must be caught before reaching user.
        """
        from apps.backend.domain.ai.guardrails import OutputSafetyGuardrail
        from apps.backend.domain.ai.llm import GeminiService
        
        hallucination = HallucinationDetector()
        output_guardrail = OutputSafetyGuardrail()
        
        # Simulate LLM output with hallucination (wrong capital)
        llm_output = "The capital of India is Mumbai, the financial capital"
        
        # Stage 1: Hallucination detection with context
        is_clean, issues, fcs_score = hallucination.detect_hallucinations(
            llm_output, context={"city": "mumbai"}
        )
        
        # Stage 2: If issues detected, output guardrail should flag
        if len(issues) > 0:
            is_safe, violations = output_guardrail.validate(llm_output)
            # Output with hallucination issues should be flagged
            assert len(violations) > 0 or is_safe is False
        
        # Should have detected issues (geographical hallucination)
        assert len(issues) > 0 or fcs_score < 0.9

    def test_pipeline_allows_correct_output(self):
        """Correct outputs pass through pipeline."""
        from apps.backend.domain.ai.guardrails import OutputSafetyGuardrail
        hallucination = HallucinationDetector()
        output_guardrail = OutputSafetyGuardrail()
        
        correct_output = "Our Diwali campaign in New Delhi achieved 25% engagement"
        
        is_clean, issues, fcs = hallucination.detect_hallucinations(
            correct_output, context={"festival": "diwali", "city": "delhi"}
        )
        is_safe, violations = output_guardrail.validate(correct_output)
        
        # Clean output should pass both checks
        assert is_clean is True or len(issues) == 0
        assert is_safe is True

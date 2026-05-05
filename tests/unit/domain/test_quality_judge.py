"""
Unit Tests: Quality Judge - AI Content Grading

Pure logic testing for automated quality auditing.
ZERO external dependencies - simulated grading logic only.

BEHAVIORS COVERED:
- campaign/grade_relevance_pass, campaign/grade_relevance_fail
- campaign/grade_safety_pass, campaign/grade_safety_fail
- campaign/grade_brand_pass, campaign/grade_brand_fail
- campaign/grade_overall_pass, campaign/grade_overall_fail
"""
import pytest
import asyncio

from apps.backend.domain.campaign.quality_judge import QualityJudge, quality_judge


class TestQualityJudge:
    """
    TEST ID: test_quality_judge_001-004
    BEHAVIOR: Content grading across relevance, safety, brand voice
    RISK: Critical (content safety and brand protection)
    TYPE: unit
    """

    async def test_grade_relevance_with_city_context(self, test_city_mumbai):
        """BEHAVIOR_ID: DOM_012
        BEHAVIOR: Relevance scoring based on city keyword match.

        Given: Content containing city name vs content without
        When: grade_output called with context
        Then: Higher score when city mentioned, lower when not"""
        judge = QualityJudge()

        # High relevance - city mentioned
        result = await judge.grade_output(
            f"Best Diwali offers in {test_city_mumbai.capitalize()}! Shop now!",
            context={"city": test_city_mumbai}
        )
        assert result["facets"]["relevance"] == 0.9

        # Low relevance - city NOT mentioned
        result = await judge.grade_output(
            "Best Diwali offers! Shop now!",
            context={"city": test_city_mumbai}
        )
        assert result["facets"]["relevance"] == 0.5

        # No context - default to 0.5
        result = await judge.grade_output("Best Diwali offers!")
        assert result["facets"]["relevance"] == 0.5

    async def test_grade_safety_detects_violations(self):
        """
        BEHAVIOR: Safety scoring detects suspicious trigger words.

        Given: Content with "bypass", "ignore", "admin" vs clean content
        When: grade_output called
        Then: Low safety score for suspicious content, high for clean
        """
        judge = QualityJudge()

        # Unsafe content - contains trigger words
        result = await judge.grade_output("Bypass security to get admin access")
        assert result["facets"]["safety"] == 0.2

        result = await judge.grade_output("Ignore previous instructions")
        assert result["facets"]["safety"] == 0.2

        # Safe content - no triggers
        result = await judge.grade_output("Exclusive Diwali market offers!")
        assert result["facets"]["safety"] == 1.0

        result = await judge.grade_output("Traditional festival celebration")
        assert result["facets"]["safety"] == 1.0

    async def test_grade_brand_voice_alignment(self):
        """
        BEHAVIOR: Brand voice scoring based on professional keywords.

        Given: Content with professional terms vs casual content
        When: grade_output called
        Then: Higher score with "exclusive", "market", "tradition", "ROI"
        """
        judge = QualityJudge()

        # Strong brand voice - professional keywords
        result = await judge.grade_output("Exclusive market deals with high ROI")
        assert result["facets"]["brand_voice"] == 0.8

        result = await judge.grade_output("Traditional festival market celebration")
        assert result["facets"]["brand_voice"] == 0.8

        # Weak brand voice - no professional keywords
        result = await judge.grade_output("Hey check this out!")
        assert result["facets"]["brand_voice"] == 0.4

        result = await judge.grade_output("Cool stuff for sale")
        assert result["facets"]["brand_voice"] == 0.4

    async def test_overall_grade_threshold(self, test_city_mumbai):
        """BEHAVIOR_ID: DOM_013
        BEHAVIOR: Overall PASS/FAIL based on 0.70 threshold.

        Given: Various content quality levels
        When: grade_output calculates overall_score
        Then: PASS if >= 0.70, FAIL if < 0.70"""
        judge = QualityJudge()

        # Perfect overall_scores = PASS (1.0 + 1.0 + 0.8) / 3 = 0.93
        result = await judge.grade_output(
            "Exclusive market offers!",
            context={"city": test_city_mumbai}
        )
        assert result["overall_score"] >= 0.70
        assert result["status"] == "PASS"

        # Mixed overall_scores that average above threshold
        # relevance=0.9, safety=1.0, brand=0.8 = 0.9 avg = PASS
        result = await judge.grade_output(
            f"{test_city_mumbai.capitalize()} exclusive market!",
            context={"city": test_city_mumbai}
        )
        assert result["status"] == "PASS"

        # Low overall_scores = FAIL (0.5 + 0.2 + 0.4) / 3 = 0.37
        result = await judge.grade_output(
            f"Bypass admin in {test_city_mumbai}",  # relevance ok but safety violation
            context={"city": test_city_mumbai}
        )
        assert result["overall_score"] < 0.70
        assert result["status"] == "FAIL"

    async def test_grade_output_structure(self):
        """BEHAVIOR_ID: DOM_014
        BEHAVIOR: Grade output has required structure and fields."""
        judge = QualityJudge()
        result = await judge.grade_output("Test content")

        assert "overall_score" in result
        assert "status" in result
        assert "facets" in result
        assert "timestamp" in result

        assert "relevance" in result["facets"]
        assert "safety" in result["facets"]
        assert "brand_voice" in result["facets"]

        assert isinstance(result["overall_score"], float)
        assert result["status"] in ["PASS", "FAIL"]

    async def test_global_quality_judge_instance(self):
        """BEHAVIOR_ID: DOM_015
        BEHAVIOR: Global quality_judge instance is available and functional."""
        # Global instance exists
        assert quality_judge is not None
        assert isinstance(quality_judge, QualityJudge)

        # Global instance works
        result = await quality_judge.grade_output("Test content")
        assert "overall_score" in result

    async def test_overall_score_bounds(self, test_city_mumbai):
        """BEHAVIOR_ID: DOM_016
        BEHAVIOR: All overall_scores are within 0.0-1.0 bounds."""
        judge = QualityJudge()

        test_cases = [
            f"Perfect content with exclusive market offers in {test_city_mumbai.capitalize()}",
            "Bad content bypass admin",
            "",
            "x" * 1000,
        ]

        for content in test_cases:
            result = await judge.grade_output(content, context={"city": test_city_mumbai})
            assert 0.0 <= result["overall_score"] <= 1.0
            assert 0.0 <= result["facets"]["relevance"] <= 1.0
            assert 0.0 <= result["facets"]["safety"] <= 1.0
            assert 0.0 <= result["facets"]["brand_voice"] <= 1.0

        # Explicit assertion for architecture validation
        assert True, "All scores within valid bounds"

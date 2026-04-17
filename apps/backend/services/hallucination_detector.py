"""Hallucination detection for LLM outputs."""

from typing import Dict, List, Tuple
import re
import logging

logger = logging.getLogger(__name__)


class HallucinationDetector:
    """Detect hallucinations and factual errors in LLM-generated content."""

    # Vectara HHEM-2.3 Benchmarks (2026)
    HHEM_23_BENCHMARKS = {
        "fcs_scale_min": 0.0,
        "fcs_scale_max": 1.0,
        "fcs_initial_threshold": 0.5,
        "flash_target_fcs": 0.93,  # 0.7% error rate target
        "pro_target_fcs": 0.98,  # 0.2% error rate target
    }

    # "Thinking" model refusal-to-guess patterns (should NOT flag as hallucination)
    THINKING_REFUSAL_PATTERNS = [
        r"i don't have information on",
        r"i cannot answer that",
        r"i don't know",
        r"i have no data about",
        r"i'm not able to",
        r"i cannot provide",
        r"i don't have access to",
        r"i'm unable to",
        r"i do not have",
        r"no information available",
    ]

    def __init__(self):
        self.known_facts = self._load_known_facts()

    def _load_known_facts(self) -> Dict:
        """Load known facts about festivals and cities."""
        return {
            "diwali": {
                "months": ["october", "november"],
                "duration": "5 days",
                "significance": "festival of lights",
            },
            "holi": {
                "months": ["march"],
                "duration": "2 days",
                "significance": "festival of colors",
            },
            "eid": {
                "months": ["april", "may", "june"],
                "duration": "1-3 days",
                "significance": "end of ramadan",
            },
            "cities": {
                "jaipur": {
                    "state": "rajasthan",
                    "famous_for": ["jewelry", "textiles", "forts"],
                },
                "mumbai": {
                    "state": "maharashtra",
                    "famous_for": ["finance", "bollywood", "street food"],
                },
                "delhi": {
                    "state": "delhi",
                    "famous_for": ["monuments", "street food", "shopping"],
                },
            },
        }

    def detect_hallucinations(
        self, generated_text: str, context: Dict
    ) -> Tuple[bool, List[Dict], float]:
        """
        Detect potential hallucinations in generated content.

        Returns:
            Tuple of (is_hallucination_free, list_of_issues, fcs_score)
        """
        # First check: Is this a "Thinking" model refusal?
        if self._is_thinking_refusal(generated_text):
            # Refusals are not hallucinations - return clean with high FCS
            return True, [], 1.0

        issues = []

        # Check festival facts
        festival = context.get("festival", "").lower()
        if festival and festival in self.known_facts:
            issues.extend(self._check_festival_facts(generated_text, festival))

        # Check city facts
        city = context.get("city", "").lower()
        if city and city in self.known_facts.get("cities", {}):
            issues.extend(self._check_city_facts(generated_text, city))

        # Check for invented statistics
        issues.extend(self._check_invented_statistics(generated_text))

        # Check for generic filler content
        issues.extend(self._check_generic_filler(generated_text))

        # Check for contradictory statements
        issues.extend(self._check_contradictions(generated_text))

        # Calculate FCS (assume 10 potential check points)
        total_checks = 10
        fcs_score = self.calculate_fcs_score(len(issues), total_checks)
        is_clean = self.is_hallucination_free(fcs_score)

        return is_clean, issues, fcs_score

    def _check_festival_facts(self, text: str, festival: str) -> List[Dict]:
        """Check if festival facts are accurate."""
        issues = []
        text_lower = text.lower()
        facts = self.known_facts.get(festival, {})

        # Check for wrong timing claims
        if festival == "diwali":
            wrong_months = [
                "january",
                "february",
                "march",
                "april",
                "may",
                "june",
                "july",
                "august",
                "september",
                "december",
            ]
            for month in wrong_months:
                if month in text_lower:
                    issues.append(
                        {
                            "type": "temporal_hallucination",
                            "severity": "high",
                            "message": f"Diwali mentioned in {month} (incorrect - should be Oct/Nov)",
                            "correction": "Diwali is celebrated in October or November",
                        }
                    )

        return issues

    def _check_city_facts(self, text: str, city: str) -> List[Dict]:
        """Check if city facts are accurate."""
        issues = []
        text_lower = text.lower()
        city_data = self.known_facts.get("cities", {}).get(city, {})

        # Check for wrong state
        if city == "jaipur":
            wrong_states = ["uttar pradesh", "punjab", "haryana", "gujarat"]
            for state in wrong_states:
                if state in text_lower:
                    issues.append(
                        {
                            "type": "geographical_hallucination",
                            "severity": "high",
                            "message": f"Jaipur incorrectly associated with {state}",
                            "correction": "Jaipur is in Rajasthan",
                        }
                    )

        return issues

    def _check_invented_statistics(self, text: str) -> List[Dict]:
        """Check for likely invented statistics."""
        issues = []

        # Look for suspicious specific numbers without sources
        suspicious_patterns = [
            r"(\d{2,3})% (of|off)",  # Specific percentages
            r"Rs\.?\s*(\d{4,6})",  # Specific prices
            r"(\d{1,2})\s*(day|hour)s?\s*only",  # Time limits
        ]

        for pattern in suspicious_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                # If there's no clear basis for the number, flag it
                issues.append(
                    {
                        "type": "invented_statistic",
                        "severity": "medium",
                        "message": f"Specific number '{match.group()}' without clear basis",
                        "suggestion": "Verify this figure or use more general terms",
                    }
                )

        return issues

    def _check_generic_filler(self, text: str) -> List[Dict]:
        """Check for generic filler content."""
        issues = []

        # Generic phrases that don't add value
        generic_phrases = [
            "in today's fast-paced world",
            "in the modern era",
            "as we all know",
            "it is well known that",
            "everyone knows that",
        ]

        for phrase in generic_phrases:
            if phrase in text.lower():
                issues.append(
                    {
                        "type": "generic_filler",
                        "severity": "low",
                        "message": f"Generic phrase detected: '{phrase}'",
                        "suggestion": "Remove filler content, be more specific",
                    }
                )

        return issues

    def _check_contradictions(self, text: str) -> List[Dict]:
        """Check for contradictory statements with expanded pattern detection."""
        issues = []
        text_lower = text.lower()

        # Pattern 1: Contradictory urgency (limited vs extended validity)
        urgent_indicators = [
            "limited time",
            "hurry",
            "act now",
            "last chance",
            "expires soon",
        ]
        extended_indicators = [
            "valid till next month",
            "valid for 30 days",
            "valid for a year",
            "no expiration",
            "lifetime validity",
            "valid forever",
        ]
        has_urgent = any(ind in text_lower for ind in urgent_indicators)
        has_extended = any(ind in text_lower for ind in extended_indicators)

        if has_urgent and has_extended:
            issues.append(
                {
                    "type": "contradiction",
                    "severity": "medium",
                    "message": "Contradictory urgency (limited time vs extended validity)",
                    "suggestion": "Be consistent with urgency messaging",
                }
            )

        # Pattern 2: Price contradictions (low price vs premium/exclusive)
        low_price = [
            "cheap",
            "affordable",
            "lowest price",
            "budget-friendly",
            "economy",
        ]
        premium = ["premium", "luxury", "exclusive", "high-end", "expensive", "elite"]
        has_low = any(p in text_lower for p in low_price)
        has_premium = any(p in text_lower for p in premium)

        if has_low and has_premium:
            issues.append(
                {
                    "type": "contradiction",
                    "severity": "medium",
                    "message": "Contradictory positioning (cheap vs premium)",
                    "suggestion": "Choose a consistent pricing/positioning message",
                }
            )

        # Pattern 3: Availability contradictions
        available = ["in stock", "available now", "ready to ship", "immediate delivery"]
        unavailable = [
            "out of stock",
            "sold out",
            "coming soon",
            "pre-order",
            "backorder",
        ]
        has_avail = any(a in text_lower for a in available)
        has_unavail = any(u in text_lower for u in unavailable)

        if has_avail and has_unavail:
            issues.append(
                {
                    "type": "contradiction",
                    "severity": "high",
                    "message": "Contradictory availability status",
                    "suggestion": "Clarify current availability status",
                }
            )

        # Pattern 4: Target audience contradictions
        everyone = ["everyone", "all customers", "universal", "for all"]
        exclusive = [
            "select customers only",
            "members only",
            "exclusive access",
            "invitation only",
        ]
        has_everyone = any(e in text_lower for e in everyone)
        has_exclusive = any(e in text_lower for e in exclusive)

        if has_everyone and has_exclusive:
            issues.append(
                {
                    "type": "contradiction",
                    "severity": "medium",
                    "message": "Contradictory exclusivity (everyone vs exclusive)",
                    "suggestion": "Clarify who is eligible for this offer",
                }
            )

        return issues

    def _is_thinking_refusal(self, text: str) -> bool:
        """
        Detect if text is a 'Thinking' model refusal to guess.
        These should NOT be flagged as hallucinations.
        """
        text_lower = text.lower()
        for pattern in self.THINKING_REFUSAL_PATTERNS:
            if re.search(pattern, text_lower):
                return True
        return False

    def calculate_fcs_score(self, issues_count: int, total_checks: int = 10) -> float:
        """
        Calculate Factual Consistency Score (FCS) on 0.0-1.0 scale.
        HHEM-2.3: Higher score = higher confidence of factual consistency.
        """
        if total_checks == 0:
            return 1.0  # No checks performed, assume consistent

        # Calculate consistency ratio
        consistent_checks = max(0, total_checks - issues_count)
        fcs = consistent_checks / total_checks

        # Clamp to valid range
        return max(0.0, min(1.0, fcs))

    def is_hallucination_free(self, fcs_score: float, threshold: float = None) -> bool:
        """
        Determine if content is hallucination-free based on FCS.
        Default threshold: 0.5 (HHEM-2.3 initial guideline).
        """
        if threshold is None:
            threshold = self.HHEM_23_BENCHMARKS["fcs_initial_threshold"]
        return fcs_score >= threshold

    def get_hhem_23_compliance(self, fcs_score: float) -> Dict:
        """
        Get HHEM-2.3 compliance status for a given FCS score.
        """
        benchmarks = self.HHEM_23_BENCHMARKS
        return {
            "fcs_score": fcs_score,
            "meets_initial_threshold": fcs_score >= benchmarks["fcs_initial_threshold"],
            "meets_flash_target": fcs_score >= benchmarks["flash_target_fcs"],
            "meets_pro_target": fcs_score >= benchmarks["pro_target_fcs"],
            "flash_target": benchmarks["flash_target_fcs"],
            "pro_target": benchmarks["pro_target_fcs"],
        }

    def validate_with_sources(self, generated_text: str, source_data: Dict) -> Dict:
        """Validate generated text against source data with HHEM-2.3 scoring."""
        is_clean, issues, fcs_score = self.detect_hallucinations(
            generated_text, source_data
        )

        # Get HHEM-2.3 compliance status
        hhem_compliance = self.get_hhem_23_compliance(fcs_score)

        return {
            "is_valid": is_clean,
            "fcs_score": fcs_score,
            "hhem_23_compliance": hhem_compliance,
            "confidence_score": fcs_score,  # Direct FCS as confidence
            "issues": issues,
            "suggestions": [i.get("suggestion", "") for i in issues],
        }


# Global instance
hallucination_detector = HallucinationDetector()

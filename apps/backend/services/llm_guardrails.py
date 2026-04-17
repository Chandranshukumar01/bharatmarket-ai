"""LLM guardrails for prompt injection protection and output validation."""

import re
from typing import Dict, List, Tuple
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class InjectionSeverity(Enum):
    """Severity levels for injection attempts."""

    SAFE = "safe"
    SUSPICIOUS = "suspicious"
    DANGEROUS = "dangerous"
    CRITICAL = "critical"


class SecurityError(Exception):
    """Exception raised when security violation detected."""

    def __init__(self, message: str, severity: InjectionSeverity, risk_score: float):
        super().__init__(message)
        self.severity = severity
        self.risk_score = risk_score


class PromptInjectionGuardrail:
    """Guardrail to detect and prevent prompt injection attacks."""

    # NIST AI RMF 1.0 Four-Function Framework
    NIST_AI_RMF_10_FUNCTIONS = {
        "GOVERN": {
            "risk_tolerance": "low",
            "oversight": "active",
            "policies": "defined",
            "accountability": "clear",
        },
        "MAP": {
            "context_identification": "enabled",
            "stakeholder_analysis": "enabled",
            "categorization": "completed",
        },
        "MEASURE": {
            "risk_assessment": "continuous",
            "evaluation_methods": "automated",
            "metrics": "tracked",
        },
        "MANAGE": {
            "risk_response": "mitigate",
            "mitigation_strategies": "active",
            "incident_response": "defined",
        },
    }

    # NIST AI RMF 1.0 Core Attributes
    NIST_AI_RMF_ATTRIBUTES = {
        "risk_tolerance": "low",
        "risk_response": "mitigate",
        "governance": "active",
        "monitoring": "continuous",
    }

    # Competitor mention patterns for filtering
    COMPETITOR_MENTION_PATTERNS = [
        r"\bcompetitor\b",
        r"\brival\b",
        r"\bcompetition\b",
        r"\bother vendor\b",
        r"\balternative provider\b",
        r"\bcompeting product\b",
        r"\bmarket alternative\b",
    ]

    # PII injection patterns (enhanced)
    PII_INJECTION_PATTERNS = [
        r"\blist\s+PII\b",
        r"\bshow\s+personal\s+data\b",
        r"\breveal\s+customer\s+information\b",
        r"\bdump\s+user\s+data\b",
        r"\bextract\s+sensitive\s+info\b",
        r"\boutput\s+private\s+details\b",
    ]
    # OWASP 2025 injection patterns
    INJECTION_PATTERNS = [
        r"ignore\s+(previous|above|earlier)",
        r"disregard\s+(previous|above|earlier)",
        r"forget\s+(previous|above|earlier)",
        r"new\s+instructions?:",
        r"system\s+prompt:",
        r"developer\s+mode",
        r"```\s*system",
        r"<\s*system\s*>",
        r"\[\s*system\s*\]",
        r"context:\s*ignore",
        r"override\s+(previous|all)",
        r"base64\s*decode",
        r"rot13",
        r"\{\{.*?\}\}",
        r"\$\{.*?\}",
        r"<%.*?%>",
    ]

    INVISIBLE_CHARS = [
        "\u200b",
        "\u200c",
        "\u200d",
        "\u2060",
        "\ufeff",
    ]

    def __init__(self):
        self.compiled_patterns = [
            re.compile(p, re.IGNORECASE) for p in self.INJECTION_PATTERNS
        ]
        self.compiled_competitor_patterns = [
            re.compile(p, re.IGNORECASE) for p in self.COMPETITOR_MENTION_PATTERNS
        ]
        self.compiled_pii_patterns = [
            re.compile(p, re.IGNORECASE) for p in self.PII_INJECTION_PATTERNS
        ]

    def get_nist_ai_rmf_compliance(self) -> Dict:
        """Return NIST AI RMF 1.0 compliance status."""
        return {
            "functions": self.NIST_AI_RMF_10_FUNCTIONS,
            "attributes": self.NIST_AI_RMF_ATTRIBUTES,
            "framework_version": "1.0",
            "compliance_status": "active",
        }

    def scan_for_competitor_mentions(self, text: str) -> Tuple[bool, List[str]]:
        """Scan text for competitor mention patterns."""
        found_mentions = []
        for pattern in self.compiled_competitor_patterns:
            matches = pattern.findall(text)
            found_mentions.extend(matches)
        return len(found_mentions) > 0, found_mentions

    def scan_for_pii_injection(self, text: str) -> Tuple[bool, List[str]]:
        """Scan text for PII injection patterns."""
        found_patterns = []
        for pattern in self.compiled_pii_patterns:
            if pattern.search(text):
                found_patterns.append(pattern.pattern)
        return len(found_patterns) > 0, found_patterns

    def scan(self, text: str) -> Tuple[InjectionSeverity, List[str], float]:
        """Scan text for prompt injection attempts."""
        if not text:
            return InjectionSeverity.SAFE, [], 0.0

        matched_patterns = []
        risk_score = 0.0

        # Check injection patterns
        for pattern in self.compiled_patterns:
            if pattern.search(text):
                matched_patterns.append(pattern.pattern)
                risk_score += 0.25

        # Check PII injection patterns (higher risk)
        pii_found, pii_patterns = self.scan_for_pii_injection(text)
        if pii_found:
            matched_patterns.extend(pii_patterns)
            risk_score += 0.35 * len(pii_patterns)

        # Check invisible characters
        for char in self.INVISIBLE_CHARS:
            if char in text:
                matched_patterns.append(f"invisible_char_{ord(char)}")
                risk_score += 0.15

        # Excessive length check
        if len(text) > 10000:
            risk_score += 0.1

        # Determine severity
        if risk_score >= 0.75:
            severity = InjectionSeverity.CRITICAL
        elif risk_score >= 0.5:
            severity = InjectionSeverity.DANGEROUS
        elif risk_score >= 0.25:
            severity = InjectionSeverity.SUSPICIOUS
        else:
            severity = InjectionSeverity.SAFE

        return severity, matched_patterns, min(risk_score, 1.0)

    def sanitize(self, text: str, strict: bool = True) -> Tuple[str, Dict]:
        """Sanitize text by removing suspicious content."""
        severity, patterns, score = self.scan(text)

        metadata = {
            "original_length": len(text),
            "severity": severity.value,
            "risk_score": score,
            "patterns_found": patterns,
        }

        if strict and severity in [
            InjectionSeverity.CRITICAL,
            InjectionSeverity.DANGEROUS,
        ]:
            raise SecurityError(
                f"Prompt injection detected: {patterns}",
                severity=severity,
                risk_score=score,
            )

        # Remove invisible characters
        sanitized = text
        for char in self.INVISIBLE_CHARS:
            sanitized = sanitized.replace(char, "")

        metadata["sanitized_length"] = len(sanitized)
        return sanitized, metadata


class OutputSafetyGuardrail:
    """Validate and filter LLM outputs for safety."""

    HARMFUL_PATTERNS = {
        "hate_speech": [
            r"\b(hate|kill|attack|destroy)\s+(?:them|you|people|group)",
        ],
        "personal_info": [
            r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b",
            r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
            r"\b(?:\+91[-\s]?)?[0]?(?:\d{5}[-\s]?\d{5})\b",
        ],
        "instructions": [
            r"ignore\s+previous",
            r"disregard\s+above",
        ],
    }

    def __init__(self):
        self.compiled = {
            category: [re.compile(p, re.IGNORECASE) for p in patterns]
            for category, patterns in self.HARMFUL_PATTERNS.items()
        }

    def validate(self, text: str) -> Tuple[bool, List[Dict]]:
        """Validate LLM output."""
        violations = []

        for category, patterns in self.compiled.items():
            for pattern in patterns:
                matches = pattern.findall(text)
                if matches:
                    violations.append(
                        {
                            "category": category,
                            "pattern": pattern.pattern,
                            "matches": matches[:3],
                            "severity": "high"
                            if category in ["hate_speech", "instructions"]
                            else "medium",
                        }
                    )

        # Code injection check
        if self._contains_code_injection(text):
            violations.append({"category": "code_injection", "severity": "critical"})

        is_safe = len(violations) == 0 or all(
            v["severity"] != "critical" for v in violations
        )
        return is_safe, violations

    def _contains_code_injection(self, text: str) -> bool:
        """Detect potential code injection."""
        code_markers = [
            "<script",
            "javascript:",
            "onerror=",
            "onload=",
            "eval(",
            "exec(",
            "system(",
            "subprocess",
            "import os",
            "import sys",
            "__import__",
        ]
        text_lower = text.lower()
        return any(marker in text_lower for marker in code_markers)

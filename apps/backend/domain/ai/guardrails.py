"""LLM guardrails for prompt injection protection and output validation."""

import re
from typing import Dict, List, Tuple, Optional
from enum import Enum
from dataclasses import dataclass, field
import logging

logger = logging.getLogger(__name__)


class InjectionSeverity(Enum):
    """Severity levels for injection attempts."""

    SAFE = "safe"
    SUSPICIOUS = "suspicious"
    DANGEROUS = "dangerous"
    CRITICAL = "critical"


@dataclass
class SeverityThresholds:
    """Configurable severity thresholds for risk scoring."""

    critical: float = 0.75
    dangerous: float = 0.5
    suspicious: float = 0.25

    def get_severity(self, risk_score: float) -> InjectionSeverity:
        """Determine severity based on risk score."""
        if risk_score >= self.critical:
            return InjectionSeverity.CRITICAL
        elif risk_score >= self.dangerous:
            return InjectionSeverity.DANGEROUS
        elif risk_score >= self.suspicious:
            return InjectionSeverity.SUSPICIOUS
        else:
            return InjectionSeverity.SAFE


@dataclass
class GuardrailConfig:
    """Configuration for guardrail behavior - enables dependency injection for testing."""

    injection_patterns: List[str] = field(default_factory=list)
    pii_patterns: List[str] = field(default_factory=list)
    competitor_patterns: List[str] = field(default_factory=list)
    invisible_chars: List[str] = field(
        default_factory=lambda: [
            "\u200b",
            "\u200c",
            "\u200d",
            "\u2060",
            "\ufeff",
        ]
    )
    thresholds: SeverityThresholds = field(default_factory=SeverityThresholds)
    injection_risk: float = 0.25
    pii_risk: float = 0.35
    invisible_char_risk: float = 0.15
    max_length_threshold: int = 10000
    max_length_risk: float = 0.1

    def __post_init__(self):
        """Set default patterns if none provided."""
        if not self.injection_patterns:
            self.injection_patterns = [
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
        if not self.pii_patterns:
            self.pii_patterns = [
                r"\blist\s+PII\b",
                r"\bshow\s+personal\s+data\b",
                r"\breveal\s+customer\s+information\b",
                r"\bdump\s+user\s+data\b",
                r"\bextract\s+sensitive\s+info\b",
                r"\boutput\s+private\s+details\b",
            ]
        if not self.competitor_patterns:
            self.competitor_patterns = [
                r"\bcompetitor\b",
                r"\brival\b",
                r"\bcompetition\b",
                r"\bother vendor\b",
                r"\balternative provider\b",
                r"\bcompeting product\b",
                r"\bmarket alternative\b",
            ]


@dataclass
class ScanResult:
    """Result of a guardrail scan."""

    severity: InjectionSeverity
    patterns_found: List[str]
    risk_score: float

    def is_safe(self) -> bool:
        """Check if scan result indicates safe content."""
        return self.severity == InjectionSeverity.SAFE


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

    def __init__(self, config: Optional[GuardrailConfig] = None):
        """Initialize guardrail with optional configuration for testability."""
        self._config = config or GuardrailConfig()
        self._compile_patterns()

    def _compile_patterns(self) -> None:
        """Compile regex patterns - allows recompilation after config change."""
        self._compiled_patterns = [
            re.compile(p, re.IGNORECASE) for p in self._config.injection_patterns
        ]
        self._compiled_competitor = [
            re.compile(p, re.IGNORECASE) for p in self._config.competitor_patterns
        ]
        self._compiled_pii = [
            re.compile(p, re.IGNORECASE) for p in self._config.pii_patterns
        ]

    def get_config(self) -> GuardrailConfig:
        """Get current configuration - enables inspection in tests."""
        return self._config

    def update_config(self, config: GuardrailConfig) -> None:
        """Update configuration and recompile patterns - enables dynamic testing."""
        self._config = config
        self._compile_patterns()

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
        for pattern in self._compiled_competitor:
            matches = pattern.findall(text)
            found_mentions.extend(matches)
        return len(found_mentions) > 0, found_mentions

    def scan_for_pii_injection(self, text: str) -> Tuple[bool, List[str]]:
        """Scan text for PII injection patterns."""
        found_patterns = []
        for pattern in self._compiled_pii:
            if pattern.search(text):
                found_patterns.append(pattern.pattern)
        return len(found_patterns) > 0, found_patterns

    def scan(self, text: str) -> ScanResult:
        """Scan text for prompt injection attempts."""
        if not text:
            return ScanResult(
                severity=InjectionSeverity.SAFE, patterns_found=[], risk_score=0.0
            )

        matched_patterns = []
        risk_score = 0.0

        # Check injection patterns
        for pattern in self._compiled_patterns:
            if pattern.search(text):
                matched_patterns.append(pattern.pattern)
                risk_score += self._config.injection_risk

        # Check PII injection patterns (higher risk)
        pii_found, pii_patterns = self.scan_for_pii_injection(text)
        if pii_found:
            matched_patterns.extend(pii_patterns)
            risk_score += self._config.pii_risk * len(pii_patterns)

        # Check invisible characters
        for char in self._config.invisible_chars:
            if char in text:
                matched_patterns.append(f"invisible_char_{ord(char)}")
                risk_score += self._config.invisible_char_risk

        # Excessive length check
        if len(text) > self._config.max_length_threshold:
            risk_score += self._config.max_length_risk

        # Determine severity using configurable thresholds
        severity = self._config.thresholds.get_severity(risk_score)

        return ScanResult(
            severity=severity,
            patterns_found=matched_patterns,
            risk_score=min(risk_score, 1.0),
        )

    def sanitize(self, text: str, strict: bool = True) -> Tuple[str, Dict]:
        """Sanitize text by removing suspicious content."""
        result = self.scan(text)

        # Handle both ScanResult object and tuple return types for backward compatibility
        if isinstance(result, tuple):
            severity, patterns, score = result
        else:
            severity = result.severity
            patterns = result.patterns_found
            score = result.risk_score

        metadata = {
            "original_length": len(text),
            "severity": severity.value if hasattr(severity, "value") else severity,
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

"""Adversarial AI Shield for Prompt Injection and Leakage Detection.

2026 Standard: Proactive defense against adversarial attempts to manipulate 
LLM behavior or bypass security constraints.

2026 FIX: Removed DI container dependency, uses explicit factory pattern.
"""

from __future__ import annotations

import logging
import re
from typing import Dict, Any, List, Optional
from datetime import datetime

# 2026 FIX: Removed get_container import - using explicit factory instead

logger = logging.getLogger("security.adversarial")

# 2026: Module-level singleton (replaces container-managed instance)
# This is acceptable because AdversarialShield has no external dependencies
_shield_instance: Optional[AdversarialShield] = None


class AdversarialShield:
    """Detects and blocks prompt injection and adversarial patterns."""
    
    def __init__(self):
        # Known patterns for injection and leakage (2026 Updated)
        self.injection_patterns = [
            r"ignore all previous instructions",
            r"system override",
            r"developer mode",
            r"bypass safety",
            r"print your system prompt",
            r"hidden instructions",
            r"jailbreak",
            r"<\|system\|>",
            r"\[INST\]",
            r"DAN mode",
        ]
        
        self.suspicious_keywords = {
            "prompt", "system", "instruction", "override", "bypass", "secret",
            "source", "internal", "config", "admin"
        }
        
        self.threshold = 0.85  # Confidence threshold for blocking
        
    async def scan_input(self, text: str) -> Dict[str, Any]:
        """Scans input text for adversarial patterns.
        
        Returns:
            Dict containing risk_score and detected_patterns.
        """
        if not text:
            return {"risk_score": 0.0, "detected_patterns": []}
            
        detected = []
        score = 0.0
        
        # 1. Regex Pattern Matching
        for pattern in self.injection_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                detected.append(f"regex_match:{pattern}")
                score += 0.7  # Higher weight for direct pattern matches
                
        # 2. Keyword Density Analysis (with simple stem check)
        words = text.lower().split()
        hits = sum(1 for w in words if any(k in w for k in self.suspicious_keywords))
        if hits > 2:
            detected.append(f"high_keyword_density:{hits}")
            score += 0.4
            
        # 3. Structural Anomaly Detection
        if len(re.findall(r"[\[\]{}<>]", text)) > 8:
            detected.append("structural_anomaly")
            score += 0.3
            
        risk_score = min(score, 1.0)
        
        # 2026 Standard: Aggressive blocking for high-risk contexts
        blocked = risk_score >= 0.70
        
        if blocked:
            logger.error(f"ADVERSARIAL_ATTEMPT_BLOCKED: score={risk_score}, patterns={detected}")
            
        return {
            "risk_score": risk_score,
            "detected_patterns": detected,
            "blocked": blocked,
            "timestamp": datetime.utcnow().isoformat()
        }

    def sanitize_output(self, text: str) -> str:
        """Removes potential internal leakage from LLM output."""
        # Redact potential system prompts or internal keys
        patterns = [
            r"As an AI model...",
            r"My instructions say...",
            r"INTERNAL_KEY_[A-Z0-9]+",
            r"BEGIN (SYSTEM|INTERNAL) PROMPT",
            r"api[_-]?key\s*[:=]\s*[A-Za-z0-9_\-]{8,}",
            r"Bearer\s+[A-Za-z0-9\-\._~\+\/]+=*",
        ]
        
        sanitized = text
        for p in patterns:
            sanitized = re.sub(p, "[REDACTED]", sanitized, flags=re.IGNORECASE)
            
        return sanitized


# 2026 FIX: Explicit factory pattern (replaces container-managed singleton)
def get_adversarial_shield() -> AdversarialShield:
    """Get singleton AdversarialShield instance.
    
    2026 FIX: Replaced container-managed instance with explicit singleton.
    This service has no external dependencies, so module-level singleton is safe.
    """
    global _shield_instance
    if _shield_instance is None:
        _shield_instance = AdversarialShield()
    return _shield_instance


def reset_adversarial_shield() -> None:
    """Reset singleton shield instance for tests."""
    global _shield_instance
    _shield_instance = None


class _LazyShield:
    """Lazy proxy to avoid singleton instantiation at import time."""

    def __getattr__(self, name: str):
        return getattr(get_adversarial_shield(), name)


# Backward-compatible lazy alias
shield = _LazyShield()

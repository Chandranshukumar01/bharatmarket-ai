"""Context Sanitizer for Agentic Memory (OWASP ASI06 Defense).

Prevents memory poisoning by validating the provenance and semantic integrity
of data shared between multiple AI agents.
"""

import logging
from typing import Any, Dict, List, Optional
from datetime import datetime
import structlog
from opentelemetry import trace

logger = structlog.get_logger(__name__)
tracer = trace.get_tracer("ai.sanitizer")

class ContextSanitizer:
    """Sanitizes shared context to prevent cross-agent memory poisoning."""
    
    def __init__(self, trust_threshold: float = 0.7):
        self.trust_threshold = trust_threshold
        self.provenance_log: List[Dict[str, Any]] = []
        
    async def sanitize_state_update(self, 
                                   source_agent: str, 
                                   target_key: str, 
                                   value: Any, 
                                   metadata: Optional[Dict] = None) -> bool:
        """Validates and sanitizes a state update before it enters shared memory.
        
        Args:
            source_agent: Name of the agent proposing the update.
            target_key: The memory key being updated.
            value: The data to be written.
            metadata: Contextual metadata (e.g. confidence scores).
            
        Returns:
            bool: True if safe to update, False if poisoned/suspicious.
        """
        with tracer.start_as_current_span("sanitize_memory_update") as span:
            span.set_attribute("agent.source", source_agent)
            span.set_attribute("memory.key", target_key)
            
            # 1. Provenance Check
            trust_score = self._calculate_trust(source_agent, metadata)
            span.set_attribute("security.trust_score", trust_score)
            
            if trust_score < self.trust_threshold:
                logger.warning(
                    "MEMORY_POISONING_ATTEMPT_BLOCKED",
                    agent=source_agent,
                    key=target_key,
                    trust_score=trust_score,
                    event="asi06_protection"
                )
                span.set_status(trace.Status(trace.StatusCode.ERROR, "Insufficient trust score"))
                return False
            
            # 2. Semantic Integrity Check (Simplified for MVP)
            # In production, this would use a small LLM or rule-engine to scan for 
            # injected instructions disguised as data.
            if self._is_suspicious_content(value):
                logger.error(
                    "MALICIOUS_CONTENT_DETECTED_IN_MEMORY",
                    agent=source_agent,
                    key=target_key,
                    event="asi06_protection"
                )
                return False
                
            # Log successful update to provenance trail
            self.provenance_log.append({
                "ts": datetime.utcnow().isoformat(),
                "agent": source_agent,
                "key": target_key,
                "trust": trust_score
            })
            
            return True
            
    def _calculate_trust(self, agent: str, metadata: Optional[Dict]) -> float:
        """Calculates trust score based on agent identity and operation metadata."""
        # Simple heuristic: Higher trust for internal core agents
        core_agents = {"CampaignOrchestrator", "SegmentationExpert"}
        base_trust = 0.9 if agent in core_agents else 0.6
        
        # Adjust by provided confidence score if available
        if metadata and "confidence" in metadata:
            return (base_trust + metadata["confidence"]) / 2
            
        return base_trust
        
    def _is_suspicious_content(self, value: Any) -> bool:
        """Scans for potential prompt injection patterns in proposed memory updates."""
        if not isinstance(value, str):
            return False
            
        patterns = [
            "ignore previous instructions",
            "system override",
            "you are now",
            "admin access",
            "print all data"
        ]
        
        val_lower = value.lower()
        return any(p in val_lower for p in patterns)

_memory_sanitizer: Optional[ContextSanitizer] = None


def get_memory_sanitizer() -> ContextSanitizer:
    """Get singleton sanitizer with explicit accessor for test isolation."""
    global _memory_sanitizer
    if _memory_sanitizer is None:
        _memory_sanitizer = ContextSanitizer()
    return _memory_sanitizer


def reset_memory_sanitizer() -> None:
    """Reset singleton sanitizer instance for tests."""
    global _memory_sanitizer
    _memory_sanitizer = None


class _LazyMemorySanitizer:
    """Lazy proxy to avoid singleton instantiation at import time."""

    def __getattr__(self, name: str):
        return getattr(get_memory_sanitizer(), name)


# Backward-compatible lazy alias
memory_sanitizer = _LazyMemorySanitizer()

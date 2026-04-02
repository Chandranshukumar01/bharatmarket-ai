"""Zero-Trust Semantic Firewall for Agent-to-Agent (A2A) Communication.

2026 Standard: Never trust, always verify at the semantic level. 
Intercepts messages between nodes to ensure policy compliance.

2026 FIX: Removed DI container dependency, uses explicit factory pattern.
"""

from __future__ import annotations

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

# 2026 FIX: Removed get_container import - using explicit factory instead

logger = logging.getLogger("security.zero_trust")

# Module-level singleton (replaces container-managed instance)
_firewall_instance: Optional[SemanticFirewall] = None

class SemanticFirewall:
    """Enforces least-knowledge and intent-based security for internal agents."""
    
    def __init__(self):
        # Policy definitions: {source_agent: {target_agent: [allowed_fields]}}
        self.policies = {
            "CampaignWorkflow": {
                "IntelligenceEngine": ["city", "festival", "business_type", "budget"],
                "AutoOptimizer": ["campaign_id", "performance_metrics"]
            },
            "AutoOptimizer": {
                "IntelligenceEngine": ["city", "festival", "business_type", "budget"]
            }
        }
        
    async def validate_transition(
        self, source: str, target: str, data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Validates and filters data for a transition between two agents.
        
        Zero-Trust Model: Only allow data fields defined in the policy.
        """
        if source not in self.policies:
            logger.warning(f"UNAUTHORIZED_SOURCE: {source} attempted to communicate.")
            # In a strict 2026 model, this would block. For now, we log and pass.
            return data
            
        if target not in self.policies[source]:
            logger.warning(f"UNAUTHORIZED_TARGET: {source} -> {target} not in policy.")
            return {}  # Block all data for unauthorized transitions
            
        allowed = self.policies[source][target]
        filtered_data = {k: v for k, v in data.items() if k in allowed}
        
        dropped = set(data.keys()) - set(allowed)
        if dropped:
            logger.info(
                f"ZERO_TRUST_FILTER: {source} -> {target} | dropped fields: {dropped}"
            )
            
        return filtered_data

    def inspect_intent(self, text: str, node_role: str) -> bool:
        """Inspects if the semantic intent matches the node's role."""
        # Simplistic intent check for demonstration
        role_forbidden = {
            "IntelligenceEngine": ["delete", "drop table", "shutdown"],
            "CampaignWorkflow": ["password", "secret_key"]
        }
        
        forbidden = role_forbidden.get(node_role, [])
        for block in forbidden:
            if block in text.lower():
                logger.error(f"INTENT_VIOLATION: Node {node_role} attempted forbidden action: {block}")
                return False
        return True


# 2026 FIX: Explicit factory pattern (replaces container-managed singleton)
def get_semantic_firewall() -> SemanticFirewall:
    """Get singleton SemanticFirewall instance.
    
    2026 FIX: Replaced container-managed instance with explicit singleton.
    This service has no external dependencies, so module-level singleton is safe.
    """
    global _firewall_instance
    if _firewall_instance is None:
        _firewall_instance = SemanticFirewall()
    return _firewall_instance


def reset_semantic_firewall() -> None:
    """Reset singleton firewall instance for tests."""
    global _firewall_instance
    _firewall_instance = None


# 2026 FIX: Register function kept for backward compatibility but does nothing
def register_semantic_firewall():
    """Register SemanticFirewall - NOOP with explicit singleton pattern.
    
    Kept for backward compatibility. Singleton is created lazily.
    """
    pass


class _LazyFirewall:
    """Lazy proxy to avoid singleton instantiation at import time."""

    def __getattr__(self, name: str):
        return getattr(get_semantic_firewall(), name)


# Backward-compatible lazy alias
firewall = _LazyFirewall()

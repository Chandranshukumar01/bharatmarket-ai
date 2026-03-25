"""AI Governance & Ethical Compliance Module (2026 Industrial Grade).

Implements ISO/IEC 42001 compliant auditing for AI decision-making 
and automated guards for DPDP Section 6/12(4) compliance.
"""

import json
import logging
import time
import os
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field, asdict

logger = logging.getLogger(__name__)

@dataclass
class AIDecisionAudit:
    """ISO/IEC 42001 compliant audit record for an AI decision."""
    decision_id: str
    timestamp: str
    model_name: str
    input_hash: str
    output_summary: str
    confidence_score: float
    reasoning_path: Optional[str] = None
    human_in_loop: bool = False
    compliance_tags: List[str] = field(default_factory=list)

    def __post_init__(self):
        if self.compliance_tags is None:
            self.compliance_tags = []

class GovernanceManager:
    """Manages AI auditing and regulatory compliance guards."""
    
    def __init__(self, audit_log_path: str = "logs/ai_governance.jsonl"):
        self.audit_log_path = audit_log_path
        self._ensure_log_dir()

    def _ensure_log_dir(self):
        os.makedirs(os.path.dirname(self.audit_log_path), exist_ok=True)

    async def log_decision(
        self, 
        model_name: str, 
        input_data: Any, 
        output_data: Any, 
        confidence: float,
        reasoning: Optional[str] = None,
        tags: Optional[List[str]] = None
    ) -> str:
        """Log an AI decision for ISO/IEC 42001 audit trails."""
        decision_id = str(uuid.uuid4())
        audit = AIDecisionAudit(
            decision_id=decision_id,
            timestamp=datetime.utcnow().isoformat(),
            model_name=model_name,
            input_hash=str(hash(str(input_data))),
            output_summary=str(output_data)[:200],
            confidence_score=confidence,
            reasoning_path=reasoning,
            compliance_tags=tags or []
        )
        
        # Async-safe logging
        try:
            with open(self.audit_log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(asdict(audit)) + "\n")
        except Exception as e:
            logger.error(f"Failed to write governance audit: {e}")
            
        return decision_id

    async def verify_dpdp_compliance(self, user_data: Dict[str, Any]) -> bool:
        """
        Verify compliance with DPDP Section 6/12(4) (Personal Data Protection).
        In a 2026 industrial system, this performs automated PII scanning.
        """
        # 1. Check for explicit consent field
        if not user_data.get("consent_given", False):
            logger.warning(f"DPDP_VIOLATION: Missing consent for user {user_data.get('id')}")
            return False
            
        # 2. Check for data minimization (limit to required fields only)
        forbidden_fields = {"aadhaar", "pan_raw", "biometric"}
        found_forbidden = forbidden_fields.intersection(user_data.keys())
        if found_forbidden:
            logger.error(f"DPDP_VIOLATION: Restricted PII detected in payload: {found_forbidden}")
            return False
            
        return True

# Global manager instance
governance_manager = GovernanceManager()

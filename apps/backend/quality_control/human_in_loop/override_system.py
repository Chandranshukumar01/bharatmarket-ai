"""Override System - Human Override for Automated Decisions

Allows authorized humans to override automated quality decisions.
Maintains full audit trail for compliance.

Safety Feature: All overrides logged, require approval, and expire automatically.
"""

from typing import Dict, List, Optional, Any, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
import hashlib
import logging

logger = logging.getLogger(__name__)


class OverrideStatus(Enum):
    """Status of override request."""
    PENDING = "pending"           # Awaiting approval
    APPROVED = "approved"         # Approved and active
    REJECTED = "rejected"         # Approval denied
    EXPIRED = "expired"         # Time limit reached
    REVOKED = "revoked"         # Manually revoked
    USED = "used"               # Successfully applied


class OverrideScope(Enum):
    """Scope of override."""
    SINGLE = "single"             # One-time use
    TEMPORARY = "temporary"     # Time-limited (hours/days)
    PERMANENT = "permanent"       # Until manually revoked


@dataclass
class OverrideRecord:
    """Record of a human override."""
    # Identification
    override_id: str
    decision_id: str
    created_at: datetime
    
    # What is being overridden
    original_decision: str
    original_action: str
    override_decision: str
    override_action: str
    
    # Justification
    reason: str
    business_justification: str
    risk_assessment: str
    
    # Requester and approver
    requested_by: str
    requester_role: str
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    
    # Scope and status
    scope: OverrideScope = OverrideScope.TEMPORARY
    status: OverrideStatus = OverrideStatus.PENDING
    expires_at: Optional[datetime] = None
    used_at: Optional[datetime] = None
    
    # Audit
    audit_hash: str = field(default="")
    related_incident: Optional[str] = None
    
    # Revocation
    revoked_by: Optional[str] = None
    revoked_at: Optional[datetime] = None
    revocation_reason: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for audit logs."""
        return {
            "override_id": self.override_id,
            "decision_id": self.decision_id,
            "created_at": self.created_at.isoformat(),
            "original_decision": self.original_decision,
            "override_decision": self.override_decision,
            "requested_by": self.requested_by,
            "approved_by": self.approved_by,
            "status": self.status.value,
            "scope": self.scope.value,
            "reason": self.reason,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None
        }
    
    def generate_audit_hash(self) -> str:
        """Generate tamper-evident audit hash."""
        material = (
            f"{self.override_id}:{self.decision_id}:{self.created_at.isoformat()}:"
            f"{self.requested_by}:{self.original_decision}:{self.override_decision}"
        )
        return hashlib.sha256(material.encode()).hexdigest()


class OverrideSystem:
    """Human override system for quality control decisions.
    
    Implements:
    - Request/approval workflow for overrides
    - Time-limited and permanent override scopes
    - Automatic expiration
    - Full audit trail
    - Emergency override capability
    
    Security: Only authorized roles can approve overrides.
    """
    
    # Role permissions
    CAN_REQUEST = ["engineer", "senior_engineer", "tech_lead", "sre"]
    CAN_APPROVE = ["tech_lead", "engineering_manager", "sre_manager", "cto"]
    CAN_EMERGENCY = ["sre", "tech_lead", "engineering_manager"]
    
    def __init__(self):
        self.overrides: Dict[str, OverrideRecord] = {}
        self.history: List[OverrideRecord] = []
        
        # Active overrides by decision
        self.active_overrides: Dict[str, str] = {}  # decision_id -> override_id
        
        # Callbacks
        self.approval_handlers: List[Callable[[OverrideRecord], None]] = []
        
        # Stats
        self.stats = {
            "total_requests": 0,
            "approved": 0,
            "rejected": 0,
            "expired": 0,
            "emergency_used": 0
        }
        
        logger.info("OverrideSystem initialized")
    
    def request_override(
        self,
        decision_id: str,
        original_decision: str,
        original_action: str,
        override_decision: str,
        override_action: str,
        reason: str,
        business_justification: str,
        requested_by: str,
        requester_role: str,
        scope: OverrideScope = OverrideScope.TEMPORARY,
        duration_hours: Optional[int] = None,
        related_incident: Optional[str] = None
    ) -> str:
        """Request an override of an automated decision.
        
        Args:
            decision_id: ID of automated decision to override
            original_decision: What the system decided
            original_action: Action the system would take
            override_decision: What human wants instead
            override_action: Action human wants to take
            reason: Technical reason for override
            business_justification: Business reason
            requested_by: Requester identity
            requester_role: Requester role
            scope: SINGLE, TEMPORARY, or PERMANENT
            duration_hours: For TEMPORARY, how long override lasts
            related_incident: Related incident ID if any
            
        Returns:
            override_id for tracking
        """
        # Validate requester can request
        if requester_role not in self.CAN_REQUEST:
            raise PermissionError(f"Role {requester_role} cannot request overrides")
        
        # Generate ID
        override_id = f"OVR-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{decision_id[-6:]}"
        
        # Calculate expiration
        if scope == OverrideScope.TEMPORARY and duration_hours:
            expires_at = datetime.now() + timedelta(hours=duration_hours)
        elif scope == OverrideScope.SINGLE:
            expires_at = datetime.now() + timedelta(hours=1)
        else:  # PERMANENT
            expires_at = None
        
        # Create record
        record = OverrideRecord(
            override_id=override_id,
            decision_id=decision_id,
            created_at=datetime.now(),
            original_decision=original_decision,
            original_action=original_action,
            override_decision=override_decision,
            override_action=override_action,
            reason=reason,
            business_justification=business_justification,
            risk_assessment="Pending approval review",
            requested_by=requested_by,
            requester_role=requester_role,
            scope=scope,
            expires_at=expires_at,
            related_incident=related_incident
        )
        
        # Generate audit hash
        record.audit_hash = record.generate_audit_hash()
        
        # Store
        self.overrides[override_id] = record
        self.stats["total_requests"] += 1
        
        # Notify approvers
        self._notify_approval_required(record)
        
        logger.info(
            f"Override requested: {override_id} by {requested_by} "
            f"for decision {decision_id}"
        )
        
        return override_id
    
    def emergency_override(
        self,
        decision_id: str,
        original_decision: str,
        override_decision: str,
        reason: str,
        requested_by: str,
        requester_role: str
    ) -> str:
        """Emergency override - auto-approved for critical situations.
        
        Can be used when:
        - System is down and override needed immediately
        - Revenue impact is severe
        - Safety/security issue
        
        Post-hoc review required within 24 hours.
        """
        if requester_role not in self.CAN_EMERGENCY:
            raise PermissionError(f"Role {requester_role} cannot use emergency override")
        
        override_id = self.request_override(
            decision_id=decision_id,
            original_decision=original_decision,
            original_action="emergency_blocked",
            override_decision=override_decision,
            override_action="emergency_approved",
            reason=f"[EMERGENCY] {reason}",
            business_justification="Emergency situation - immediate action required",
            requested_by=requested_by,
            requester_role=requester_role,
            scope=OverrideScope.TEMPORARY,
            duration_hours=4  # Short duration for emergency
        )
        
        # Auto-approve
        record = self.overrides[override_id]
        record.status = OverrideStatus.APPROVED
        record.approved_by = f"[AUTO-EMERGENCY] {requested_by}"
        record.approved_at = datetime.now()
        record.risk_assessment = "Emergency override - post-hoc review required"
        
        # Activate
        self.active_overrides[decision_id] = override_id
        self.stats["emergency_used"] += 1
        
        logger.critical(
            f"EMERGENCY OVERRIDE ACTIVATED: {override_id} by {requested_by}"
        )
        
        return override_id
    
    def approve_override(
        self,
        override_id: str,
        approved_by: str,
        approver_role: str,
        risk_assessment: str
    ) -> bool:
        """Approve an override request."""
        # Validate approver
        if approver_role not in self.CAN_APPROVE:
            raise PermissionError(f"Role {approver_role} cannot approve overrides")
        
        record = self.overrides.get(override_id)
        if not record:
            return False
        
        if record.status != OverrideStatus.PENDING:
            logger.warning(f"Cannot approve {override_id} - status is {record.status}")
            return False
        
        # Update record
        record.status = OverrideStatus.APPROVED
        record.approved_by = approved_by
        record.approved_at = datetime.now()
        record.risk_assessment = risk_assessment
        
        # Activate
        self.active_overrides[record.decision_id] = override_id
        self.stats["approved"] += 1
        
        logger.info(f"Override approved: {override_id} by {approved_by}")
        return True
    
    def reject_override(
        self,
        override_id: str,
        rejected_by: str,
        reason: str
    ) -> bool:
        """Reject an override request."""
        record = self.overrides.get(override_id)
        if not record:
            return False
        
        record.status = OverrideStatus.REJECTED
        record.revoked_by = rejected_by
        record.revocation_reason = reason
        
        self.stats["rejected"] += 1
        
        logger.info(f"Override rejected: {override_id} by {rejected_by}: {reason}")
        return True
    
    def revoke_override(
        self,
        override_id: str,
        revoked_by: str,
        reason: str
    ) -> bool:
        """Revoke an active override."""
        record = self.overrides.get(override_id)
        if not record:
            return False
        
        if record.status not in [OverrideStatus.APPROVED, OverrideStatus.USED]:
            return False
        
        record.status = OverrideStatus.REVOKED
        record.revoked_by = revoked_by
        record.revoked_at = datetime.now()
        record.revocation_reason = reason
        
        # Deactivate
        if record.decision_id in self.active_overrides:
            del self.active_overrides[record.decision_id]
        
        logger.info(f"Override revoked: {override_id} by {revoked_by}: {reason}")
        return True
    
    def use_override(self, override_id: str) -> bool:
        """Mark an override as used (applied to a decision)."""
        record = self.overrides.get(override_id)
        if not record:
            return False
        
        if record.status != OverrideStatus.APPROVED:
            return False
        
        record.status = OverrideStatus.USED
        record.used_at = datetime.now()
        
        # For SINGLE scope, deactivate immediately
        if record.scope == OverrideScope.SINGLE:
            del self.active_overrides[record.decision_id]
        
        logger.info(f"Override used: {override_id}")
        return True
    
    def check_override(self, decision_id: str) -> Optional[OverrideRecord]:
        """Check if there's an active override for a decision."""
        override_id = self.active_overrides.get(decision_id)
        if not override_id:
            return None
        
        record = self.overrides.get(override_id)
        if not record:
            return None
        
        # Check expiration
        if record.expires_at and datetime.now() > record.expires_at:
            record.status = OverrideStatus.EXPIRED
            del self.active_overrides[decision_id]
            self.stats["expired"] += 1
            logger.info(f"Override expired: {override_id}")
            return None
        
        return record
    
    def cleanup_expired(self) -> int:
        """Clean up expired overrides. Returns count cleaned."""
        expired = []
        now = datetime.now()
        
        for decision_id, override_id in list(self.active_overrides.items()):
            record = self.overrides.get(override_id)
            if record and record.expires_at and now > record.expires_at:
                expired.append((decision_id, override_id))
        
        for decision_id, override_id in expired:
            record = self.overrides[override_id]
            record.status = OverrideStatus.EXPIRED
            del self.active_overrides[decision_id]
            self.stats["expired"] += 1
            logger.info(f"Cleaned up expired override: {override_id}")
        
        return len(expired)
    
    def get_pending_approvals(self) -> List[OverrideRecord]:
        """Get all pending override requests."""
        return [
            record for record in self.overrides.values()
            if record.status == OverrideStatus.PENDING
        ]
    
    def get_active_overrides(self) -> List[OverrideRecord]:
        """Get all currently active overrides."""
        return [
            self.overrides[oid] for oid in self.active_overrides.values()
            if oid in self.overrides
        ]
    
    def get_override_history(
        self,
        decision_id: Optional[str] = None,
        requested_by: Optional[str] = None,
        status: Optional[OverrideStatus] = None
    ) -> List[OverrideRecord]:
        """Get override history with filters."""
        history = list(self.overrides.values())
        
        if decision_id:
            history = [h for h in history if h.decision_id == decision_id]
        
        if requested_by:
            history = [h for h in history if h.requested_by == requested_by]
        
        if status:
            history = [h for h in history if h.status == status]
        
        return sorted(history, key=lambda x: x.created_at, reverse=True)
    
    def register_approval_handler(self, handler: Callable[[OverrideRecord], None]):
        """Register callback for approval notifications."""
        self.approval_handlers.append(handler)
    
    def _notify_approval_required(self, record: OverrideRecord):
        """Notify that approval is required."""
        for handler in self.approval_handlers:
            try:
                handler(record)
            except Exception as e:
                logger.error(f"Approval handler failed: {e}")
    
    def get_audit_report(self, since: Optional[datetime] = None) -> Dict[str, Any]:
        """Generate comprehensive audit report."""
        overrides = list(self.overrides.values())
        
        if since:
            overrides = [o for o in overrides if o.created_at >= since]
        
        return {
            "summary": {
                "total_overrides": len(overrides),
                "by_status": {
                    status.value: len([o for o in overrides if o.status == status])
                    for status in OverrideStatus
                },
                "by_scope": {
                    scope.value: len([o for o in overrides if o.scope == scope])
                    for scope in OverrideScope
                },
                "emergency_overrides": len([
                    o for o in overrides
                    if o.status == OverrideStatus.APPROVED and "EMERGENCY" in o.reason
                ]),
                "avg_approval_time_hours": self._calculate_avg_approval_time(overrides)
            },
            "stats": self.stats,
            "active_overrides": len(self.active_overrides),
            "recent_overrides": [
                o.to_dict() for o in sorted(overrides, key=lambda x: x.created_at, reverse=True)[:10]
            ]
        }
    
    def _calculate_avg_approval_time(self, overrides: List[OverrideRecord]) -> float:
        """Calculate average approval time."""
        approved = [
            o for o in overrides
            if o.status in [OverrideStatus.APPROVED, OverrideStatus.USED]
            and o.approved_at
        ]
        
        if not approved:
            return 0.0
        
        times = [
            (o.approved_at - o.created_at).total_seconds() / 3600
            for o in approved
        ]
        
        return sum(times) / len(times)
    
    def verify_audit_integrity(self) -> bool:
        """Verify integrity of all audit hashes."""
        for record in self.overrides.values():
            expected_hash = record.generate_audit_hash()
            if record.audit_hash != expected_hash:
                logger.critical(f"AUDIT HASH MISMATCH: {record.override_id}")
                return False
        
        return True

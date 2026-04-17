"""Human-in-the-Loop - Structured Human Oversight System

Implements DPDP-compliant human review queue and override system.
Ensures human judgment for critical decisions while maintaining audit trails.

Industry Standard: Human oversight for AI decisions affecting users (EU AI Act, DPDP)
"""

from typing import List, Dict, Optional, Any, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
import asyncio
import logging

logger = logging.getLogger(__name__)


class ReviewPriority(Enum):
    """Priority levels for human review."""
    CRITICAL = 1    # DPDP compliance, legal risk, safety
    HIGH = 2        # SLO violations, revenue impact
    MEDIUM = 3      # Degraded predictions, anomalies
    LOW = 4         # Minor issues, optimization suggestions


class ReviewStatus(Enum):
    """Status of review item."""
    PENDING = "pending"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    ESCALATED = "escalated"
    DEFERRED = "deferred"


@dataclass
class ReviewItem:
    """Item requiring human review."""
    # Identification
    item_id: str
    created_at: datetime
    
    # Content
    component: str
    description: str
    
    # Classification (priority must come before fields with defaults)
    priority: ReviewPriority
    category: str = "general"  # compliance, quality, safety, optimization
    
    # Context (has default, must come after non-default fields)
    context: Dict[str, Any] = field(default_factory=dict)
    
    # Status tracking
    status: ReviewStatus = field(default=ReviewStatus.PENDING)
    assigned_to: Optional[str] = None
    assigned_at: Optional[datetime] = None
    
    # Resolution
    reviewed_at: Optional[datetime] = None
    reviewed_by: Optional[str] = None
    decision: Optional[str] = None
    decision_notes: Optional[str] = None
    
    # DPDP compliance fields
    dpdp_required: bool = False
    consent_id: Optional[str] = None
    
    # SLA tracking
    sla_deadline: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "item_id": self.item_id,
            "created_at": self.created_at.isoformat(),
            "component": self.component,
            "description": self.description[:100],
            "priority": self.priority.name,
            "category": self.category,
            "status": self.status.value,
            "assigned_to": self.assigned_to,
            "reviewed_by": self.reviewed_by,
            "decision": self.decision,
            "dpdp_required": self.dpdp_required
        }


class ReviewQueue:
    """Priority-based queue for human review of quality decisions.
    
    Implements:
    - Priority-based queue (Critical > High > Medium > Low)
    - SLA tracking and escalation
    - DPDP compliance tracking
    - Load balancing across reviewers
    """
    
    # SLA targets in hours
    SLA_TARGETS = {
        ReviewPriority.CRITICAL: 2,
        ReviewPriority.HIGH: 8,
        ReviewPriority.MEDIUM: 24,
        ReviewPriority.LOW: 72
    }
    
    def __init__(self):
        self.queue: Dict[str, ReviewItem] = {}  # item_id -> item
        self.completed: List[ReviewItem] = []
        
        # Reviewer assignments
        self.reviewers: List[str] = []
        self.reviewer_load: Dict[str, int] = {}  # reviewer -> count
        
        # Notification callbacks
        self.notification_handlers: List[Callable[[ReviewItem], None]] = []
        
        # Stats
        self.stats = {
            "submitted": 0,
            "resolved": 0,
            "escalated": 0,
            "avg_resolution_hours": 0.0
        }
        
        logger.info("ReviewQueue initialized")
    
    def submit_for_review(
        self,
        component: str,
        description: str,
        priority: ReviewPriority,
        category: str = "general",
        context: Optional[Dict] = None,
        dpdp_required: bool = False,
        consent_id: Optional[str] = None
    ) -> str:
        """Submit an item for human review.
        
        Args:
            component: Component needing review
            description: What needs review
            priority: ReviewPriority level
            category: Type of review
            context: Additional context data
            dpdp_required: If DPDP compliance review needed
            consent_id: Related consent record ID
            
        Returns:
            item_id for tracking
        """
        # Generate ID
        item_id = f"REV-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{len(self.queue)}"
        
        # Calculate SLA deadline
        sla_hours = self.SLA_TARGETS.get(priority, 24)
        sla_deadline = datetime.now() + timedelta(hours=sla_hours)
        
        # Create item
        item = ReviewItem(
            item_id=item_id,
            created_at=datetime.now(),
            component=component,
            description=description,
            context=context or {},
            priority=priority,
            category=category,
            sla_deadline=sla_deadline,
            dpdp_required=dpdp_required,
            consent_id=consent_id
        )
        
        # Store
        self.queue[item_id] = item
        self.stats["submitted"] += 1
        
        # Notify
        self._notify_item_submitted(item)
        
        logger.info(
            f"Review submitted: {item_id} [{priority.name}] {component}: {description[:50]}"
        )
        
        return item_id
    
    def assign_to_reviewer(self, item_id: str, reviewer: str) -> bool:
        """Assign an item to a reviewer."""
        item = self.queue.get(item_id)
        if not item:
            return False
        
        item.status = ReviewStatus.IN_REVIEW
        item.assigned_to = reviewer
        item.assigned_at = datetime.now()
        
        # Track load
        self.reviewer_load[reviewer] = self.reviewer_load.get(reviewer, 0) + 1
        
        logger.info(f"Item {item_id} assigned to {reviewer}")
        return True
    
    def get_next_item(self, reviewer: str, prefer_category: Optional[str] = None) -> Optional[ReviewItem]:
        """Get next item for a reviewer (auto-assigns).
        
        Returns highest priority available item.
        """
        # Get pending items
        pending = [
            item for item in self.queue.values()
            if item.status == ReviewStatus.PENDING
        ]
        
        if not pending:
            return None
        
        # Sort by priority then SLA deadline
        pending.sort(key=lambda x: (x.priority.value, x.sla_deadline or datetime.max))
        
        # Prefer requested category if specified
        if prefer_category:
            category_match = [i for i in pending if i.category == prefer_category]
            if category_match:
                selected = category_match[0]
                self.assign_to_reviewer(selected.item_id, reviewer)
                return selected
        
        # Return highest priority
        selected = pending[0]
        self.assign_to_reviewer(selected.item_id, reviewer)
        return selected
    
    def complete_review(
        self,
        item_id: str,
        reviewer: str,
        decision: str,
        notes: Optional[str] = None
    ) -> bool:
        """Complete a review with decision."""
        item = self.queue.get(item_id)
        if not item:
            return False
        
        # Validate reviewer is assigned
        if item.assigned_to != reviewer:
            logger.warning(f"Reviewer {reviewer} not assigned to {item_id}")
            return False
        
        # Update item
        item.status = ReviewStatus.APPROVED if decision == "approved" else ReviewStatus.REJECTED
        item.reviewed_by = reviewer
        item.reviewed_at = datetime.now()
        item.decision = decision
        item.decision_notes = notes
        
        # Move to completed
        self.completed.append(item)
        del self.queue[item_id]
        
        # Update stats
        self.stats["resolved"] += 1
        
        # Update reviewer load
        if reviewer in self.reviewer_load:
            self.reviewer_load[reviewer] -= 1
        
        # Update average resolution time
        resolution_hours = (item.reviewed_at - item.created_at).total_seconds() / 3600
        self._update_avg_resolution(resolution_hours)
        
        logger.info(f"Review completed: {item_id} by {reviewer} -> {decision}")
        return True
    
    def escalate_item(
        self,
        item_id: str,
        reason: str,
        escalated_by: str
    ) -> bool:
        """Escalate item to higher level review."""
        item = self.queue.get(item_id)
        if not item:
            return False
        
        item.status = ReviewStatus.ESCALATED
        item.decision_notes = f"Escalated by {escalated_by}: {reason}"
        
        # Increase priority if possible
        if item.priority == ReviewPriority.HIGH:
            item.priority = ReviewPriority.CRITICAL
            item.sla_deadline = datetime.now() + timedelta(hours=2)
        
        self.stats["escalated"] += 1
        
        logger.warning(f"Review escalated: {item_id} by {escalated_by}: {reason}")
        return True
    
    def defer_item(self, item_id: str, defer_until: datetime, reason: str) -> bool:
        """Defer an item to later review."""
        item = self.queue.get(item_id)
        if not item:
            return False
        
        item.status = ReviewStatus.DEFERRED
        item.sla_deadline = defer_until
        item.decision_notes = f"Deferred: {reason}"
        
        logger.info(f"Review deferred: {item_id} until {defer_until}: {reason}")
        return True
    
    def get_pending_items(
        self,
        priority: Optional[ReviewPriority] = None,
        category: Optional[str] = None,
        component: Optional[str] = None
    ) -> List[ReviewItem]:
        """Get pending review items with optional filters."""
        pending = [
            item for item in self.queue.values()
            if item.status in [ReviewStatus.PENDING, ReviewStatus.IN_REVIEW]
        ]
        
        if priority:
            pending = [i for i in pending if i.priority == priority]
        
        if category:
            pending = [i for i in pending if i.category == category]
        
        if component:
            pending = [i for i in pending if i.component == component]
        
        # Sort by priority then SLA
        return sorted(pending, key=lambda x: (x.priority.value, x.sla_deadline or datetime.max))
    
    def get_overdue_items(self) -> List[ReviewItem]:
        """Get items past their SLA deadline."""
        now = datetime.now()
        return [
            item for item in self.queue.values()
            if item.sla_deadline and item.sla_deadline < now
            and item.status not in [ReviewStatus.APPROVED, ReviewStatus.REJECTED]
        ]
    
    def check_sla_compliance(self) -> Dict[str, Any]:
        """Check SLA compliance statistics."""
        now = datetime.now()
        
        pending = self.get_pending_items()
        overdue = self.get_overdue_items()
        
        # SLA risk items (due within 1 hour)
        at_risk = [
            item for item in pending
            if item.sla_deadline and (item.sla_deadline - now) < timedelta(hours=1)
            and item not in overdue
        ]
        
        return {
            "total_pending": len(pending),
            "overdue": len(overdue),
            "at_risk": len(at_risk),
            "compliance_rate": (
                (len(pending) - len(overdue)) / len(pending) * 100
                if pending else 100
            ),
            "oldest_pending_hours": (
                (now - min(p.created_at for p in pending)).total_seconds() / 3600
                if pending else 0
            )
        }
    
    def get_reviewer_stats(self) -> Dict[str, Any]:
        """Get statistics for each reviewer."""
        stats = {}
        
        for reviewer in self.reviewers:
            reviewer_items = [
                item for item in self.completed
                if item.reviewed_by == reviewer
            ]
            
            if reviewer_items:
                avg_time = sum(
                    (item.reviewed_at - item.created_at).total_seconds() / 3600
                    for item in reviewer_items
                    if item.reviewed_at
                ) / len(reviewer_items)
            else:
                avg_time = 0
            
            stats[reviewer] = {
                "completed_reviews": len(reviewer_items),
                "current_load": self.reviewer_load.get(reviewer, 0),
                "avg_resolution_hours": avg_time
            }
        
        return stats
    
    def register_notification_handler(self, handler: Callable[[ReviewItem], None]):
        """Register callback for review notifications."""
        self.notification_handlers.append(handler)
    
    def _notify_item_submitted(self, item: ReviewItem):
        """Notify handlers of new review item."""
        for handler in self.notification_handlers:
            try:
                handler(item)
            except Exception as e:
                logger.error(f"Notification handler failed: {e}")
    
    def _update_avg_resolution(self, hours: float):
        """Update average resolution time."""
        current = self.stats["avg_resolution_hours"]
        n = self.stats["resolved"]
        
        # Weighted average
        self.stats["avg_resolution_hours"] = (
            (current * (n - 1) + hours) / n if n > 0 else hours
        )
    
    def get_queue_summary(self) -> Dict[str, Any]:
        """Get comprehensive queue summary."""
        pending = self.get_pending_items()
        
        return {
            "queue_stats": {
                "total_pending": len(pending),
                "by_priority": {
                    p.name: len([i for i in pending if i.priority == p])
                    for p in ReviewPriority
                },
                "by_category": {}
            },
            "sla_status": self.check_sla_compliance(),
            "reviewer_stats": self.get_reviewer_stats(),
            "overall_stats": self.stats,
            "dpdp_items": len([i for i in pending if i.dpdp_required]),
            "critical_items": [
                i.to_dict() for i in pending
                if i.priority == ReviewPriority.CRITICAL
            ][:5]
        }

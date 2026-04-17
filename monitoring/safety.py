"""Safety System - Emergency overrides and kill switches.

Critical safety mechanisms for production operation:
1. Emergency override (kill switch)
2. Shadow mode operation
3. Human review queue
4. Decision throttling
"""
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List


@dataclass
class OverrideRecord:
    """Record of an emergency override."""
    timestamp: datetime
    reason: str
    user: str
    version: Optional[str]
    duration_minutes: Optional[int]


class SafetySwitch:
    """Emergency safety mechanisms for control plane."""
    
    OVERRIDE_ENV_VAR = "QUALITY_CONTROL_DISABLED"
    OVERRIDE_REASON_VAR = "OVERRIDE_REASON"
    SHADOW_MODE_VAR = "CONTROL_PLANE_MODE"
    
    def __init__(self):
        self.override_history: List[OverrideRecord] = []
    
    @staticmethod
    def is_emergency_override() -> bool:
        """Check if emergency override is active."""
        return os.getenv(SafetySwitch.OVERRIDE_ENV_VAR, "").lower() in ["true", "1", "yes"]
    
    @staticmethod
    def get_override_reason() -> str:
        """Get reason for override (audit requirement)."""
        return os.getenv(SafetySwitch.OVERRIDE_REASON_VAR, "No reason provided")
    
    @staticmethod
    def is_shadow_mode() -> bool:
        """Check if running in shadow mode."""
        return os.getenv(SafetySwitch.SHADOW_MODE_VAR, "active").lower() == "shadow"
    
    def check_override(self, version: Optional[str] = None) -> tuple[bool, str]:
        """Check if should emergency proceed, with reason."""
        if self.is_emergency_override():
            reason = self.get_override_reason()
            
            # Record the override
            record = OverrideRecord(
                timestamp=datetime.now(),
                reason=reason,
                user=os.getenv("USER", "unknown"),
                version=version,
                duration_minutes=None
            )
            self.override_history.append(record)
            
            print(f"🚨 EMERGENCY OVERRIDE ACTIVE: {reason}")
            print(f"   Version: {version or 'unknown'}")
            print(f"   User: {record.user}")
            print(f"   ⚠️ Quality control is DISABLED - proceed with caution")
            
            return True, reason
        
        return False, ""
    
    def get_override_stats(self) -> dict:
        """Get statistics on overrides."""
        if not self.override_history:
            return {"total_overrides": 0}
        
        recent = [r for r in self.override_history 
                  if (datetime.now() - r.timestamp).days < 30]
        
        return {
            "total_overrides": len(self.override_history),
            "recent_30d": len(recent),
            "last_override": self.override_history[-1].timestamp.isoformat() if self.override_history else None,
            "common_reasons": self._get_common_reasons()
        }
    
    def _get_common_reasons(self) -> dict:
        """Get most common override reasons."""
        from collections import Counter
        reasons = [r.reason for r in self.override_history]
        return dict(Counter(reasons).most_common(5))


class HumanReviewQueue:
    """Queue for decisions requiring human review."""
    
    def __init__(self):
        self.pending: List[dict] = []
        self.reviewed: List[dict] = []
    
    def add(self, decision, version: str, priority: str = "normal"):
        """Add decision to review queue."""
        item = {
            "id": f"review_{len(self.pending)}_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "timestamp": datetime.now().isoformat(),
            "version": version,
            "decision": decision.to_dict(),
            "priority": priority,
            "status": "pending"
        }
        self.pending.append(item)
        print(f"📋 Added to review queue: {item['id']} (priority: {priority})")
        return item["id"]
    
    def review(self, review_id: str, approved: bool, reviewer: str, notes: str = ""):
        """Mark item as reviewed."""
        for item in self.pending:
            if item["id"] == review_id:
                item["status"] = "approved" if approved else "rejected"
                item["reviewed_at"] = datetime.now().isoformat()
                item["reviewer"] = reviewer
                item["notes"] = notes
                
                self.pending.remove(item)
                self.reviewed.append(item)
                
                action = "✅ APPROVED" if approved else "❌ REJECTED"
                print(f"{action}: {review_id} by {reviewer}")
                return True
        
        print(f"⚠️ Review ID not found: {review_id}")
        return False
    
    def get_pending(self, priority_filter: Optional[str] = None) -> list:
        """Get pending reviews."""
        if priority_filter:
            return [r for r in self.pending if r["priority"] == priority_filter]
        return self.pending
    
    def get_stats(self) -> dict:
        """Get queue statistics."""
        by_priority = {"high": 0, "normal": 0, "low": 0}
        for item in self.pending:
            by_priority[item.get("priority", "normal")] += 1
        
        return {
            "pending": len(self.pending),
            "reviewed_24h": len([
                r for r in self.reviewed
                if (datetime.now() - datetime.fromisoformat(r["reviewed_at"])).days < 1
            ]),
            "by_priority": by_priority,
            "avg_review_time_hours": self._avg_review_time()
        }
    
    def _avg_review_time(self) -> Optional[float]:
        """Calculate average review time."""
        times = []
        for item in self.reviewed[-100:]:  # Last 100
            if "reviewed_at" in item:
                created = datetime.fromisoformat(item["timestamp"])
                reviewed = datetime.fromisoformat(item["reviewed_at"])
                hours = (reviewed - created).total_seconds() / 3600
                times.append(hours)
        
        return sum(times) / len(times) if times else None


class DecisionThrottler:
    """Throttle decisions to prevent cascading blocks."""
    
    def __init__(self, max_blocks_per_hour: int = 5):
        self.max_blocks_per_hour = max_blocks_per_hour
        self.block_history: List[datetime] = []
    
    def should_throttle(self) -> tuple[bool, str]:
        """Check if decisions should be throttled."""
        # Clean old blocks (> 1 hour)
        cutoff = datetime.now() - 3600  # 1 hour ago
        self.block_history = [
            b for b in self.block_history
            if (datetime.now() - b).total_seconds() < 3600
        ]
        
        if len(self.block_history) >= self.max_blocks_per_hour:
            return True, f"Throttled: {len(self.block_history)} blocks in last hour"
        
        return False, ""
    
    def record_block(self):
        """Record a block decision."""
        self.block_history.append(datetime.now())
    
    def get_throttle_stats(self) -> dict:
        """Get throttling statistics."""
        return {
            "blocks_last_hour": len(self.block_history),
            "max_allowed": self.max_blocks_per_hour,
            "throttle_active": len(self.block_history) >= self.max_blocks_per_hour
        }


# Convenience function for quick safety check
def safety_check(version: Optional[str] = None) -> tuple[bool, str]:
    """Quick safety check. Returns (should_proceed, reason)."""
    safety = SafetySwitch()
    
    # Check emergency override
    is_override, reason = safety.check_override(version)
    if is_override:
        return True, f"Emergency override: {reason}"
    
    # Check shadow mode
    if safety.is_shadow_mode():
        return True, "Shadow mode (logging only)"
    
    return False, "Active mode - quality control engaged"

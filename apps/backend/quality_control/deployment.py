"""Quality Control Deployment Configuration

Production deployment configuration for the self-validating quality system.
Includes shadow mode, gradual rollout, and monitoring setup.
"""

from typing import Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum


class DeploymentPhase(Enum):
    """Deployment phases for gradual rollout."""
    SHADOW = "shadow"           # Observe only, don't block
    CANARY = "canary"           # Block only critical, 10% traffic
    PARTIAL = "partial"         # Block high/critical, 50% traffic
    FULL = "full"               # Full enforcement, 100% traffic


@dataclass
class DeploymentConfig:
    """Configuration for quality system deployment."""
    phase: DeploymentPhase
    block_critical: bool
    block_high: bool
    block_medium: bool
    traffic_percentage: int
    alert_channels: list
    auto_remediation: bool
    human_review_required: bool


# Deployment configurations by phase
DEPLOYMENT_PHASES = {
    DeploymentPhase.SHADOW: DeploymentConfig(
        phase=DeploymentPhase.SHADOW,
        block_critical=False,      # Only alert
        block_high=False,
        block_medium=False,
        traffic_percentage=100,      # All traffic observed
        alert_channels=["slack", "email"],
        auto_remediation=False,
        human_review_required=False
    ),
    
    DeploymentPhase.CANARY: DeploymentConfig(
        phase=DeploymentPhase.CANARY,
        block_critical=True,       # Block critical
        block_high=False,          # Alert only
        block_medium=False,
        traffic_percentage=10,     # 10% of decisions
        alert_channels=["slack", "pagerduty", "email"],
        auto_remediation=False,
        human_review_required=True  # Human reviews all blocks
    ),
    
    DeploymentPhase.PARTIAL: DeploymentConfig(
        phase=DeploymentPhase.PARTIAL,
        block_critical=True,
        block_high=True,            # Block high
        block_medium=False,
        traffic_percentage=50,
        alert_channels=["slack", "pagerduty"],
        auto_remediation=True,     # Auto-remediate where safe
        human_review_required=True
    ),
    
    DeploymentPhase.FULL: DeploymentConfig(
        phase=DeploymentPhase.FULL,
        block_critical=True,
        block_high=True,
        block_medium=True,          # Block medium
        traffic_percentage=100,
        alert_channels=["slack", "pagerduty"],
        auto_remediation=True,
        human_review_required=False  # Only critical need human
    )
}


class QualitySystemDeployer:
    """Manage deployment of quality control system."""
    
    def __init__(self):
        self.current_phase: Optional[DeploymentPhase] = None
        self.config: Optional[DeploymentConfig] = None
        self.metrics: Dict[str, Any] = {
            "violations_detected": 0,
            "actions_blocked": 0,
            "false_positives": 0,
            "human_overrides": 0
        }
    
    def deploy_phase(self, phase: DeploymentPhase) -> bool:
        """Deploy quality system in specified phase."""
        self.current_phase = phase
        self.config = DEPLOYMENT_PHASES[phase]
        
        print(f"🚀 Deploying quality system: {phase.value} mode")
        print(f"   - Critical violations: {'BLOCK' if self.config.block_critical else 'ALERT'}")
        print(f"   - High violations: {'BLOCK' if self.config.block_high else 'ALERT'}")
        print(f"   - Traffic: {self.config.traffic_percentage}%")
        print(f"   - Human review: {'Required' if self.config.human_review_required else 'Optional'}")
        
        return True
    
    def check_readiness(self) -> Dict[str, bool]:
        """Check if system is ready for next phase."""
        if not self.current_phase:
            return {"ready": False, "reason": "No phase deployed"}
        
        checks = {
            "low_false_positives": self.metrics.get("false_positives", 0) < 5,
            "human_review_catching_up": self.metrics.get("pending_reviews", 0) < 10,
            "system_stable": self.metrics.get("system_errors", 0) == 0,
            "alerts_working": self.metrics.get("alerts_sent", 0) > 0
        }
        
        all_pass = all(checks.values())
        
        return {
            "ready": all_pass,
            "checks": checks,
            "current_phase": self.current_phase.value
        }
    
    def promote_to_next_phase(self) -> Optional[DeploymentPhase]:
        """Promote to next deployment phase if ready."""
        if not self.current_phase:
            return None
        
        readiness = self.check_readiness()
        if not readiness["ready"]:
            print(f"⏳ Not ready for promotion. Issues: {[k for k,v in readiness['checks'].items() if not v]}")
            return None
        
        # Phase progression
        progression = [
            DeploymentPhase.SHADOW,
            DeploymentPhase.CANARY,
            DeploymentPhase.PARTIAL,
            DeploymentPhase.FULL
        ]
        
        current_idx = progression.index(self.current_phase)
        if current_idx < len(progression) - 1:
            next_phase = progression[current_idx + 1]
            self.deploy_phase(next_phase)
            return next_phase
        
        print("✅ Already at FULL deployment")
        return None
    
    def get_deployment_status(self) -> Dict[str, Any]:
        """Get current deployment status."""
        return {
            "phase": self.current_phase.value if self.current_phase else None,
            "config": {
                "block_critical": self.config.block_critical if self.config else False,
                "block_high": self.config.block_high if self.config else False,
                "traffic_percentage": self.config.traffic_percentage if self.config else 0
            },
            "metrics": self.metrics,
            "readiness": self.check_readiness()
        }

"""Go/No-Go decision matrix for production deployment."""

from typing import Dict, List
from dataclasses import dataclass
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class Decision(Enum):
    GO = "go"
    NO_GO = "no_go"
    CONDITIONAL = "conditional"


@dataclass
class CheckPoint:
    name: str
    required: bool
    passed: bool
    notes: str = ""


class GoNoGoDecision:
    """Production deployment decision matrix."""
    
    REQUIRED_CHECKS = [
        "security_scan_clean",
        "all_tests_passing",
        "staging_validation",
        "performance_baseline_met",
        "monitoring_configured",
        "rollback_plan_ready",
        "documentation_updated"
    ]
    
    def __init__(self):
        self.checks: List[CheckPoint] = []
    
    def add_check(self, name: str, required: bool, passed: bool, notes: str = ""):
        """Add a checkpoint."""
        self.checks.append(CheckPoint(name, required, passed, notes))
    
    def evaluate(self) -> Dict:
        """Evaluate all checks and make decision."""
        required_passed = all(
            c.passed for c in self.checks if c.required
        )
        
        optional_passed = sum(
            1 for c in self.checks if not c.required and c.passed
        )
        optional_total = sum(
            1 for c in self.checks if not c.required
        )
        
        # Decision logic
        if required_passed and optional_passed >= optional_total * 0.8:
            decision = Decision.GO
        elif required_passed:
            decision = Decision.CONDITIONAL
        else:
            decision = Decision.NO_GO
        
        return {
            "decision": decision.value,
            "required_checks_passed": required_passed,
            "optional_checks": f"{optional_passed}/{optional_total}",
            "checks": [
                {
                    "name": c.name,
                    "required": c.required,
                    "passed": c.passed,
                    "notes": c.notes
                }
                for c in self.checks
            ],
            "recommendations": self._generate_recommendations(decision)
        }
    
    def _generate_recommendations(self, decision: Decision) -> List[str]:
        """Generate recommendations based on decision."""
        if decision == Decision.GO:
            return [
                "All critical checks passed - proceed with deployment",
                "Deploy during low-traffic window (2-4 AM IST)",
                "Monitor closely for first 30 minutes",
                "Keep rollback plan ready"
            ]
        elif decision == Decision.CONDITIONAL:
            return [
                "Address failed optional checks before deployment",
                "Consider risk vs reward for proceeding",
                "Have rollback plan ready and tested",
                "Monitor extra carefully post-deployment"
            ]
        else:
            return [
                "CRITICAL: Fix failed required checks immediately",
                "Do not proceed with deployment",
                "Re-run decision matrix after fixes",
                "Escalate to engineering leadership"
            ]


def run_go_no_go_decision() -> Dict:
    """Run Go/No-Go decision process."""
    decision = GoNoGoDecision()
    
    # Add example checks (would be based on actual validation)
    decision.add_check("security_scan_clean", True, True)
    decision.add_check("all_tests_passing", True, True)
    decision.add_check("staging_validation", True, True)
    decision.add_check("performance_baseline_met", True, True)
    decision.add_check("monitoring_configured", True, True)
    decision.add_check("rollback_plan_ready", True, True)
    decision.add_check("documentation_updated", True, True)
    
    return decision.evaluate()

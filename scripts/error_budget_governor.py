#!/usr/bin/env python3
"""Error budget tracking and governance for SLOs.

Calculates error budget burn rate and governs deployment decisions.
Part of SRE practice - balances reliability and velocity.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict


@dataclass
class SLOConfig:
    """SLO configuration."""
    name: str
    target: float  # e.g., 0.999 for 99.9%
    window_days: int  # e.g., 30 for monthly
    metric_type: str  # 'availability', 'latency', 'error_rate'


@dataclass
class ErrorBudget:
    """Error budget status."""
    slo_name: str
    target: float
    budget_total: float
    budget_used: float
    budget_remaining: float
    burn_rate: float  # % of budget burned per day
    days_remaining: float  # days until budget exhausted
    status: str  # 'healthy', 'at_risk', 'exhausted'


class ErrorBudgetGovernor:
    """Track and govern error budgets for SLOs."""
    
    # Default SLOs
    DEFAULT_SLOS = [
        SLOConfig("uptime", 0.999, 30, "availability"),
        SLOConfig("error_rate", 0.99, 30, "error_rate"),
        SLOConfig("p95_latency", 0.95, 30, "latency"),  # 95% under threshold
    ]
    
    def __init__(self, data_dir: str = "./monitoring_data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
        self.budget_file = self.data_dir / "error_budgets.json"
        self.history_file = self.data_dir / "budget_history.json"
        
        self.slos: List[SLOConfig] = self.DEFAULT_SLOS.copy()
        self.budgets: Dict[str, ErrorBudget] = {}
        self.history: List[Dict] = []
        
        self._load_data()
    
    def _load_data(self):
        """Load existing budget data."""
        if self.budget_file.exists():
            with open(self.budget_file) as f:
                data = json.load(f)
                self.budgets = {
                    k: ErrorBudget(**v) for k, v in data.items()
                }
        
        if self.history_file.exists():
            with open(self.history_file) as f:
                self.history = json.load(f)
    
    def _save_data(self):
        """Save budget data."""
        with open(self.budget_file, 'w') as f:
            json.dump(
                {k: {
                    'slo_name': v.slo_name,
                    'target': v.target,
                    'budget_total': v.budget_total,
                    'budget_used': v.budget_used,
                    'budget_remaining': v.budget_remaining,
                    'burn_rate': v.burn_rate,
                    'days_remaining': v.days_remaining,
                    'status': v.status
                } for k, v in self.budgets.items()},
                f,
                indent=2
            )
        
        with open(self.history_file, 'w') as f:
            json.dump(self.history[-1000:], f, indent=2)  # Keep last 1000 records
    
    def calculate_budget(self, slo_name: str, current_value: float) -> ErrorBudget:
        """Calculate error budget for an SLO."""
        slo = next((s for s in self.slos if s.name == slo_name), None)
        if not slo:
            raise ValueError(f"Unknown SLO: {slo_name}")
        
        # Calculate budget
        budget_total = 1.0 - slo.target  # e.g., 0.1% = 0.001
        budget_used = max(0, current_value - slo.target) if slo.metric_type == "error_rate" else max(0, slo.target - current_value)
        budget_remaining = budget_total - budget_used
        
        # Calculate burn rate (assume linear over window)
        days_elapsed = 15  # Assume mid-month
        burn_rate = budget_used / days_elapsed if days_elapsed > 0 else 0
        days_remaining = budget_remaining / burn_rate if burn_rate > 0 else 30
        
        # Determine status
        if budget_remaining <= 0:
            status = "exhausted"
        elif budget_remaining / budget_total < 0.5:  # < 50% remaining
            status = "at_risk"
        else:
            status = "healthy"
        
        budget = ErrorBudget(
            slo_name=slo_name,
            target=slo.target,
            budget_total=budget_total,
            budget_used=budget_used,
            budget_remaining=budget_remaining,
            burn_rate=burn_rate,
            days_remaining=days_remaining,
            status=status
        )
        
        self.budgets[slo_name] = budget
        
        # Record history
        self.history.append({
            "timestamp": datetime.utcnow().isoformat(),
            "slo": slo_name,
            "current_value": current_value,
            "budget_remaining": budget_remaining,
            "status": status
        })
        
        self._save_data()
        return budget
    
    def get_deployment_decision(self) -> Dict:
        """Get deployment decision based on error budgets."""
        if not self.budgets:
            return {
                "decision": "proceed",
                "reason": "No budget data yet",
                "risk_level": "unknown"
            }
        
        # Check if any budget is exhausted
        exhausted = [b for b in self.budgets.values() if b.status == "exhausted"]
        at_risk = [b for b in self.budgets.values() if b.status == "at_risk"]
        
        if exhausted:
            return {
                "decision": "halt",
                "reason": f"{len(exhausted)} SLO(s) budget exhausted",
                "affected_slos": [b.slo_name for b in exhausted],
                "risk_level": "critical"
            }
        
        if at_risk:
            return {
                "decision": "proceed_with_caution",
                "reason": f"{len(at_risk)} SLO(s) at risk",
                "affected_slos": [b.slo_name for b in at_risk],
                "risk_level": "medium",
                "requirements": [
                    "Mandatory canary deployment",
                    "Enhanced monitoring",
                    "Rollback plan ready"
                ]
            }
        
        return {
            "decision": "proceed",
            "reason": "All SLOs healthy",
            "risk_level": "low"
        }
    
    def update_from_metrics(self):
        """Update all budgets from current metrics."""
        try:
            from monitoring.metrics import metrics
            snapshot = metrics.snapshot()
            
            # Uptime (calculated from error rate)
            error_rate = snapshot.system['error_rate']
            uptime = 1.0 - error_rate
            self.calculate_budget("uptime", uptime)
            
            # Error rate
            self.calculate_budget("error_rate", error_rate)
            
            # P95 latency (target: < 100ms)
            p95 = snapshot.system['latency_percentiles']['p95']
            latency_compliance = 1.0 if p95 < 100 else 0.0
            self.calculate_budget("p95_latency", latency_compliance)
            
        except Exception as e:
            print(f"⚠️  Could not update from metrics: {e}")
    
    def print_budgets(self):
        """Print error budget status."""
        print("\n" + "="*60)
        print("💰 ERROR BUDGET STATUS")
        print("="*60)
        
        if not self.budgets:
            print("\nNo budgets calculated yet. Run update_from_metrics().")
            print("="*60)
            return
        
        for slo_name, budget in self.budgets.items():
            emoji = {
                "healthy": "✅",
                "at_risk": "⚠️",
                "exhausted": "🛑"
            }.get(budget.status, "❓")
            
            print(f"\n{emoji} {slo_name.upper()}")
            print(f"  Target: {budget.target:.3%}")
            print(f"  Budget Total: {budget.budget_total:.4%}")
            print(f"  Budget Used: {budget.budget_used:.4%}")
            print(f"  Budget Remaining: {budget.budget_remaining:.4%}")
            print(f"  Burn Rate: {budget.burn_rate:.5%}/day")
            print(f"  Days Until Exhausted: {budget.days_remaining:.1f}")
            print(f"  Status: {budget.status.upper()}")
        
        # Deployment decision
        decision = self.get_deployment_decision()
        print(f"\n🚀 DEPLOYMENT DECISION: {decision['decision'].upper()}")
        print(f"   Reason: {decision['reason']}")
        print(f"   Risk Level: {decision['risk_level'].upper()}")
        
        if 'requirements' in decision:
            print("   Requirements:")
            for req in decision['requirements']:
                print(f"     - {req}")
        
        print("="*60)


def main():
    """CLI for error budget governance."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Error Budget Governor")
    parser.add_argument("--update", action="store_true", help="Update from metrics")
    parser.add_argument("--show", action="store_true", help="Show budgets")
    parser.add_argument("--decision", action="store_true", help="Show deployment decision")
    
    args = parser.parse_args()
    
    governor = ErrorBudgetGovernor()
    
    if args.update:
        governor.update_from_metrics()
        print("✅ Error budgets updated from current metrics")
    
    if args.show:
        governor.print_budgets()
    
    if args.decision:
        decision = governor.get_deployment_decision()
        print(f"\n🚀 DEPLOYMENT DECISION: {decision['decision'].upper()}")
        print(f"   Reason: {decision['reason']}")
        print(f"   Risk Level: {decision['risk_level'].upper()}")
    
    if not any([args.update, args.show, args.decision]):
        parser.print_help()


if __name__ == "__main__":
    main()

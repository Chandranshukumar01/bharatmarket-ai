"""SLO-Based Failure Budget Evaluator.

Replaces static failure counts with service-level objective (SLO) based evaluation.

SLOs define acceptable thresholds:
- Availability: 99.9%
- Latency p95: 500ms
- Error rate: 0.1%

Budgets are consumed as failures occur, with alerts when exceeded.
"""
from dataclasses import dataclass
from typing import Dict, List, Optional
from enum import Enum
import time
import json


class SLOStatus(Enum):
    PASSING = "passing"
    WARNING = "warning"  # 80% of budget consumed
    VIOLATING = "violating"  # Budget exceeded
    UNKNOWN = "unknown"


@dataclass
class SLODefinition:
    """Definition of a service level objective."""
    name: str
    target: float  # e.g., 0.999 for 99.9%
    threshold: float  # e.g., 500 for 500ms
    window_seconds: int = 3600  # 1 hour default
    
    def is_breached(self, actual: float) -> bool:
        """Check if actual value breaches SLO."""
        if "latency" in self.name.lower():
            return actual > self.threshold  # Latency: lower is better
        else:
            return actual < self.target  # Availability: higher is better


@dataclass  
class BudgetStatus:
    """Current status of failure budget."""
    slo_name: str
    consumed: float  # 0.0 to 1.0
    remaining: float  # 0.0 to 1.0
    status: SLOStatus
    trend: str  # "improving", "degrading", "stable"
    time_to_exhaustion: Optional[str]  # e.g., "2h 30m"


class SLOBudget:
    """SLO-based failure budget management."""
    
    # Default SLOs for the system
    DEFAULT_SLOS = {
        "availability": SLODefinition(
            name="availability",
            target=0.999,  # 99.9% uptime
            threshold=0.999,
            window_seconds=3600
        ),
        "latency_p95": SLODefinition(
            name="latency_p95",
            target=0.95,  # 95% of requests under threshold
            threshold=500,  # 500ms
            window_seconds=3600
        ),
        "error_rate": SLODefinition(
            name="error_rate",
            target=0.999,  # 99.9% success rate
            threshold=0.001,  # 0.1% error rate
            window_seconds=3600
        )
    }
    
    def __init__(self, slos: Optional[Dict[str, SLODefinition]] = None):
        self.slos = slos or self.DEFAULT_SLOS.copy()
        self._history: List[Dict] = []
        self._current_window_start = time.time()
    
    def evaluate(self, metrics: Dict[str, float]) -> Dict[str, BudgetStatus]:
        """Evaluate current metrics against SLO budgets."""
        results = {}
        
        for slo_name, slo in self.slos.items():
            actual = metrics.get(slo_name)
            if actual is None:
                results[slo_name] = BudgetStatus(
                    slo_name=slo_name,
                    consumed=0.0,
                    remaining=1.0,
                    status=SLOStatus.UNKNOWN,
                    trend="unknown",
                    time_to_exhaustion=None
                )
                continue
            
            # Calculate budget consumption
            if "latency" in slo_name.lower():
                consumed = min(1.0, actual / slo.threshold)
            else:
                consumed = max(0.0, (slo.target - actual) / slo.target)
            
            # Determine status
            if slo.is_breached(actual):
                status = SLOStatus.VIOLATING
            elif consumed > 0.8:
                status = SLOStatus.WARNING
            else:
                status = SLOStatus.PASSING
            
            # Calculate trend
            trend = self._calculate_trend(slo_name, consumed)
            
            # Estimate time to exhaustion
            tte = self._estimate_time_to_exhaustion(slo_name, consumed, trend)
            
            results[slo_name] = BudgetStatus(
                slo_name=slo_name,
                consumed=round(consumed, 3),
                remaining=round(1.0 - consumed, 3),
                status=status,
                trend=trend,
                time_to_exhaustion=tte
            )
        
        # Record for history
        self._history.append({
            "timestamp": time.time(),
            "metrics": metrics,
            "status": {k: v.status.value for k, v in results.items()}
        })
        
        return results
    
    def _calculate_trend(self, slo_name: str, current_consumed: float) -> str:
        """Calculate trend based on recent history."""
        if len(self._history) < 2:
            return "stable"
        
        # Get last 5 data points for this SLO
        recent = [
            h for h in self._history[-5:]
            if slo_name in h["metrics"]
        ]
        
        if len(recent) < 2:
            return "stable"
        
        values = [h["metrics"][slo_name] for h in recent]
        
        # Simple linear trend
        if len(values) >= 2:
            first_avg = sum(values[:len(values)//2]) / (len(values)//2)
            second_avg = sum(values[len(values)//2:]) / (len(values) - len(values)//2)
            
            diff = second_avg - first_avg
            threshold = values[0] * 0.1  # 10% change
            
            if abs(diff) < threshold:
                return "stable"
            elif diff > 0:
                return "degrading"
            else:
                return "improving"
        
        return "stable"
    
    def _estimate_time_to_exhaustion(
        self,
        slo_name: str,
        consumed: float,
        trend: str
    ) -> Optional[str]:
        """Estimate time until budget is exhausted."""
        if consumed >= 1.0:
            return "EXHAUSTED"
        
        if trend != "degrading":
            return None  # Not degrading, no estimate needed
        
        # Simple projection based on recent consumption rate
        if len(self._history) < 2:
            return None
        
        recent = [h for h in self._history[-10:] if slo_name in h["metrics"]]
        if len(recent) < 2:
            return None
        
        # Calculate rate of consumption increase
        first = recent[0]["metrics"][slo_name]
        last = recent[-1]["metrics"][slo_name]
        time_span = recent[-1]["timestamp"] - recent[0]["timestamp"]
        
        if time_span == 0:
            return None
        
        rate = (last - first) / time_span
        
        if rate <= 0:
            return None  # Not increasing
        
        remaining = 1.0 - consumed
        seconds_to_exhaustion = remaining / rate
        
        # Format as human-readable
        hours = int(seconds_to_exhaustion // 3600)
        minutes = int((seconds_to_exhaustion % 3600) // 60)
        
        if hours > 0:
            return f"{hours}h {minutes}m"
        else:
            return f"{minutes}m"
    
    def assert_budget(self, metrics: Dict[str, float], critical_slos: List[str] = None):
        """Assert that critical SLOs are not violated."""
        critical = critical_slos or ["availability", "error_rate"]
        results = self.evaluate(metrics)
        
        violations = []
        for slo_name in critical:
            status = results.get(slo_name)
            if status and status.status == SLOStatus.VIOLATING:
                violations.append(
                    f"{slo_name}: consumed {status.consumed:.1%} of budget"
                )
        
        if violations:
            raise AssertionError(
                f"SLO budget violations detected:\n" + "\n".join(violations)
            )
    
    def get_summary(self) -> Dict:
        """Get summary of current budget status."""
        if not self._history:
            return {"status": "no_data"}
        
        latest = self._history[-1]
        results = self.evaluate(latest["metrics"])
        
        return {
            "window_start": self._current_window_start,
            "window_duration": time.time() - self._current_window_start,
            "total_checks": len(self._history),
            "current_status": {
                name: {
                    "consumed": status.consumed,
                    "remaining": status.remaining,
                    "status": status.status.value,
                    "trend": status.trend
                }
                for name, status in results.items()
            }
        }


def evaluate_slo_budget(
    total_tests: int,
    failed_tests: int,
    slow_tests: int,
    total_duration: float
) -> Dict:
    """Convenience function to evaluate SLO budget from test run."""
    budget = SLOBudget()
    
    metrics = {
        "availability": (total_tests - failed_tests) / total_tests if total_tests > 0 else 1.0,
        "error_rate": failed_tests / total_tests if total_tests > 0 else 0.0,
        "latency_p95": total_duration / max(1, total_tests)  # Simplified
    }
    
    return budget.evaluate(metrics)


# Global budget instance for chaos tests
_chaos_budget = SLOBudget()


def get_chaos_budget() -> SLOBudget:
    """Get global chaos test budget instance."""
    return _chaos_budget

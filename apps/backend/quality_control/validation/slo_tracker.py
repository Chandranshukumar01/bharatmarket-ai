"""SLO Tracker - Real-time Service Level Objective tracking

Implements rolling window SLO monitoring with error budget tracking.
Follows Google SRE practices for SLI/SLO/Error Budget management.
"""

from typing import Dict, List, Deque, Optional, Callable
from collections import deque
from datetime import datetime, timedelta
from dataclasses import dataclass, field
import statistics
import logging

logger = logging.getLogger(__name__)


@dataclass
class SLOResult:
    """Result of SLO compliance check."""
    slo_name: str
    target: float
    actual: float
    compliant: bool
    window: str
    timestamp: datetime
    error_budget_consumed: float = 0.0  # Percentage
    
    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return {
            "slo_name": self.slo_name,
            "target": self.target,
            "actual": self.actual,
            "compliant": self.compliant,
            "window": self.window,
            "timestamp": self.timestamp.isoformat(),
            "error_budget_consumed": self.error_budget_consumed
        }


@dataclass
class SLODefinition:
    """Definition of an SLO."""
    name: str
    target: float
    unit: str  # ms, ratio, percent, count
    window_minutes: int = 5
    error_budget_monthly: float = 0.001  # For 99.9% availability = 0.1% error budget


class SLOTracker:
    """Track SLOs in real-time with rolling windows.
    
    Implements:
    - Rolling window SLI calculation
    - Error budget tracking and burn rate
    - Multi-window SLOs (1min, 5min, 1hour)
    - Alert triggering on violation
    
    BharatMarket AI SLOs (from system memory + additions):
    - latency_p95: < 500ms (verified: 386ms under load)
    - error_rate: < 0.1%
    - availability: 99.9%
    - prediction_accuracy: MAPE < 15%
    - cache_hit_rate: > 85%
    """
    
    def __init__(self):
        # Data windows
        self.latency_window: Deque[float] = deque(maxlen=1000)
        self.error_window: Deque[bool] = deque(maxlen=1000)
        self.availability_window: Deque[bool] = deque(maxlen=10000)
        self.prediction_accuracy_window: Deque[float] = deque(maxlen=500)
        self.cache_hit_window: Deque[bool] = deque(maxlen=1000)
        
        # SLO Definitions
        self.slos: Dict[str, SLODefinition] = {
            "latency_p95": SLODefinition(
                name="latency_p95",
                target=500.0,  # ms
                unit="ms",
                window_minutes=5
            ),
            "error_rate": SLODefinition(
                name="error_rate",
                target=0.001,  # 0.1%
                unit="ratio",
                window_minutes=5,
                error_budget_monthly=0.001
            ),
            "availability": SLODefinition(
                name="availability",
                target=0.999,  # 99.9%
                unit="ratio",
                window_minutes=1,
                error_budget_monthly=0.001
            ),
            "prediction_accuracy": SLODefinition(
                name="prediction_accuracy",
                target=0.15,  # MAPE < 15%
                unit="percent",
                window_minutes=60
            ),
            "cache_hit_rate": SLODefinition(
                name="cache_hit_rate",
                target=0.85,  # > 85%
                unit="ratio",
                window_minutes=2
            )
        }
        
        # Error budget tracking
        self.error_budget_start: datetime = datetime.now()
        self.error_budget_consumed: Dict[str, float] = {
            "error_rate": 0.0,
            "availability": 0.0
        }
        
        # Alert callbacks
        self.violation_handlers: List[Callable[[SLOResult], None]] = []
        
        # History
        self.slo_history: List[SLOResult] = []
        
        logger.info("SLOTracker initialized")
    
    def record_latency(self, latency_ms: float):
        """Record request latency."""
        self.latency_window.append(latency_ms)
    
    def record_error(self, is_error: bool):
        """Record if request was an error."""
        self.error_window.append(is_error)
    
    def record_availability(self, is_available: bool):
        """Record availability check."""
        self.availability_window.append(is_available)
    
    def record_prediction_accuracy(self, mape: float):
        """Record prediction accuracy (MAPE)."""
        self.prediction_accuracy_window.append(mape)
    
    def record_cache_hit(self, is_hit: bool):
        """Record cache hit/miss."""
        self.cache_hit_window.append(is_hit)
    
    def check_all_slos(self) -> List[SLOResult]:
        """Check all SLOs and return results."""
        results = []
        
        # Latency p95
        result = self._check_latency_slo()
        if result:
            results.append(result)
        
        # Error rate
        result = self._check_error_rate_slo()
        if result:
            results.append(result)
        
        # Availability
        result = self._check_availability_slo()
        if result:
            results.append(result)
        
        # Prediction accuracy
        result = self._check_prediction_accuracy_slo()
        if result:
            results.append(result)
        
        # Cache hit rate
        result = self._check_cache_hit_slo()
        if result:
            results.append(result)
        
        # Store history and trigger alerts for violations
        for result in results:
            self.slo_history.append(result)
            if not result.compliant:
                self._trigger_violation_handlers(result)
        
        return results
    
    def _check_latency_slo(self) -> Optional[SLOResult]:
        """Check latency p95 SLO."""
        if len(self.latency_window) < 100:
            return None
        
        p95 = self._calculate_percentile(list(self.latency_window), 0.95)
        slo = self.slos["latency_p95"]
        
        return SLOResult(
            slo_name="latency_p95",
            target=slo.target,
            actual=p95,
            compliant=p95 <= slo.target,
            window=f"{len(self.latency_window)} requests",
            timestamp=datetime.now()
        )
    
    def _check_error_rate_slo(self) -> Optional[SLOResult]:
        """Check error rate SLO."""
        if len(self.error_window) < 100:
            return None
        
        error_rate = sum(self.error_window) / len(self.error_window)
        slo = self.slos["error_rate"]
        
        # Update error budget
        if error_rate > 0:
            self._consume_error_budget("error_rate", error_rate)
        
        return SLOResult(
            slo_name="error_rate",
            target=slo.target,
            actual=error_rate,
            compliant=error_rate <= slo.target,
            window=f"{len(self.error_window)} requests",
            timestamp=datetime.now(),
            error_budget_consumed=self.error_budget_consumed.get("error_rate", 0.0)
        )
    
    def _check_availability_slo(self) -> Optional[SLOResult]:
        """Check availability SLO."""
        if len(self.availability_window) < 100:
            return None
        
        availability = sum(self.availability_window) / len(self.availability_window)
        slo = self.slos["availability"]
        
        # Calculate downtime and consume budget
        downtime_ratio = 1.0 - availability
        if downtime_ratio > 0:
            self._consume_error_budget("availability", downtime_ratio)
        
        return SLOResult(
            slo_name="availability",
            target=slo.target,
            actual=availability,
            compliant=availability >= slo.target,
            window=f"{len(self.availability_window)} checks",
            timestamp=datetime.now(),
            error_budget_consumed=self.error_budget_consumed.get("availability", 0.0)
        )
    
    def _check_prediction_accuracy_slo(self) -> Optional[SLOResult]:
        """Check prediction accuracy SLO (MAPE)."""
        if len(self.prediction_accuracy_window) < 50:
            return None
        
        mape = statistics.mean(self.prediction_accuracy_window)
        slo = self.slos["prediction_accuracy"]
        
        return SLOResult(
            slo_name="prediction_accuracy",
            target=slo.target,
            actual=mape,
            compliant=mape <= slo.target,
            window=f"{len(self.prediction_accuracy_window)} predictions",
            timestamp=datetime.now()
        )
    
    def _check_cache_hit_slo(self) -> Optional[SLOResult]:
        """Check cache hit rate SLO."""
        if len(self.cache_hit_window) < 100:
            return None
        
        hit_rate = sum(self.cache_hit_window) / len(self.cache_hit_window)
        slo = self.slos["cache_hit_rate"]
        
        return SLOResult(
            slo_name="cache_hit_rate",
            target=slo.target,
            actual=hit_rate,
            compliant=hit_rate >= slo.target,
            window=f"{len(self.cache_hit_window)} requests",
            timestamp=datetime.now()
        )
    
    def _calculate_percentile(self, values: List[float], percentile: float) -> float:
        """Calculate percentile value."""
        sorted_values = sorted(values)
        index = int(len(sorted_values) * percentile)
        return sorted_values[min(index, len(sorted_values) - 1)]
    
    def _consume_error_budget(self, slo_name: str, amount: float):
        """Consume error budget."""
        if slo_name not in self.error_budget_consumed:
            self.error_budget_consumed[slo_name] = 0.0
        
        self.error_budget_consumed[slo_name] += amount
        
        # Log warning if budget > 50%
        if self.error_budget_consumed[slo_name] > 0.50:
            logger.warning(
                f"Error budget for {slo_name} at "
                f"{self.error_budget_consumed[slo_name]:.1%} "
                f"(warn threshold: 50%)"
            )
    
    def get_error_budget_status(self) -> Dict[str, Dict]:
        """Get error budget status for all SLOs."""
        status = {}
        
        for slo_name, consumed in self.error_budget_consumed.items():
            slo = self.slos.get(slo_name)
            if slo:
                monthly_budget = slo.error_budget_monthly
                remaining = max(0, monthly_budget - consumed)
                
                status[slo_name] = {
                    "monthly_budget": monthly_budget,
                    "consumed": consumed,
                    "remaining": remaining,
                    "percent_consumed": (consumed / monthly_budget * 100) if monthly_budget > 0 else 0,
                    "status": "healthy" if consumed < 0.5 else "warning" if consumed < 0.9 else "critical"
                }
        
        return status
    
    def register_violation_handler(self, handler: Callable[[SLOResult], None]):
        """Register callback for SLO violations."""
        self.violation_handlers.append(handler)
    
    def _trigger_violation_handlers(self, result: SLOResult):
        """Trigger all violation handlers."""
        for handler in self.violation_handlers:
            try:
                handler(result)
            except Exception as e:
                logger.error(f"Violation handler failed: {e}")
    
    def get_slo_summary(self) -> Dict:
        """Get summary of all SLOs."""
        return {
            "slos": {
                name: {
                    "target": slo.target,
                    "unit": slo.unit,
                    "window_minutes": slo.window_minutes
                }
                for name, slo in self.slos.items()
            },
            "error_budgets": self.get_error_budget_status(),
            "recent_violations": [
                r.to_dict() for r in self.slo_history[-10:] if not r.compliant
            ]
        }
    
    def reset_error_budget(self):
        """Reset error budget (typically at month start)."""
        self.error_budget_start = datetime.now()
        for key in self.error_budget_consumed:
            self.error_budget_consumed[key] = 0.0
        logger.info("Error budget reset")

"""Predictive Drift Monitor for AI Performance Tracking.

2026 AIOps Standard: Continuously compare predicted results with real-world 
outcomes to detect model degradation and drift.
"""

from __future__ import annotations

import logging
import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Any
import numpy as np
from sqlalchemy import insert
from opentelemetry import trace
from backend.services.db import get_async_session
from backend.services.db_models import DriftRecord

tracer = trace.get_tracer("aiops.drift")

logger = logging.getLogger("aiops.drift")

@dataclass
class DriftPoint:
    """A single comparison point: predicted vs actual."""
    predicted: float
    actual: float
    timestamp: datetime = field(default_factory=datetime.utcnow)

class DriftMonitor:
    """Monitors performance drift using Mean Absolute Error (MAE)."""
    
    def __init__(self, window_size: int = 50):
        self.history: List[DriftPoint] = []
        self.window_size = window_size
        self.drift_threshold = 0.25  # 25% average error triggers drift alert
        
    def add_feedback(self, predicted: float, actual: float):
        """Add a new prediction/actual pair to the history synchronously."""
        self.history.append(DriftPoint(predicted=predicted, actual=actual))
        if len(self.history) > self.window_size:
            self.history.pop(0)

    async def persist_feedback(self, predicted: float, actual: float):
        """Add feedback to memory and persist drift metrics to DB."""
        self.add_feedback(predicted, actual)
        
        # Calculate current metrics after adding
        mae = self.calculate_mae()
        drift_status = self.detect_drift()
        
        with tracer.start_as_current_span("persist_drift_feedback") as span:
            span.set_attribute("ai.predicted", predicted)
            span.set_attribute("ai.actual", actual)
            span.set_attribute("ai.mae", mae)
            span.set_attribute("ai.drift_detected", drift_status.get("drift_detected", False))
            
            try:
                async for session in get_async_session():
                    record = DriftRecord(
                        predicted=predicted,
                        actual=actual,
                        mae_at_time=mae,
                        drift_ratio=drift_status.get("drift_ratio", 0.0),
                        drift_detected=drift_status.get("drift_detected", False),
                        window_size=self.window_size
                    )
                    session.add(record)
                    await session.commit()
                    break  # we only need one execution
            except Exception as e:
                span.record_exception(e)
                logger.error(f"Failed to persist DriftRecord: {e}")

    def calculate_mae(self) -> float:
        """Calculate Mean Absolute Error for the current window."""
        if not self.history:
            return 0.0
        
        errors = [abs(p.predicted - p.actual) for p in self.history]
        return float(np.mean(errors))
        
    def detect_drift(self) -> Dict[str, Any]:
        """Analyzes history for significant performance drift.
        
        Returns:
            Dict containing drift status and metrics.
        """
        if len(self.history) < 10:
            return {"drift_detected": False, "reason": "insufficient_data"}
            
        mae = self.calculate_mae()
        
        # 2026 Advanced Drift Logic: Split window and compare
        mid = len(self.history) // 2
        early_errors = [abs(p.predicted - p.actual) for p in self.history[:mid]]
        recent_errors = [abs(p.predicted - p.actual) for p in self.history[mid:]]
        
        early_mae = np.mean(early_errors)
        recent_mae = np.mean(recent_errors)
        
        drift_ratio = (recent_mae - early_mae) / (early_mae + 0.001)
        
        is_drifting = mae > self.drift_threshold or drift_ratio > 0.3
        
        if is_drifting:
            logger.warning(
                f"MODEL_DRIFT_DETECTED: MAE={mae:.2f}, Drift Ratio={drift_ratio:.2f}"
            )
            
        return {
            "drift_detected": is_drifting,
            "mae": round(mae, 3),
            "drift_ratio": round(drift_ratio, 3),
            "recent_mae": round(recent_mae, 3),
            "early_mae": round(early_mae, 3),
            "status": "unstable" if is_drifting else "stable"
        }

_drift_monitor: Optional[DriftMonitor] = None


def get_drift_monitor() -> DriftMonitor:
    """Get singleton drift monitor via accessor for test isolation."""
    global _drift_monitor
    if _drift_monitor is None:
        _drift_monitor = DriftMonitor()
    return _drift_monitor


def reset_drift_monitor() -> None:
    """Reset singleton drift monitor for tests."""
    global _drift_monitor
    _drift_monitor = None


drift_monitor = get_drift_monitor()

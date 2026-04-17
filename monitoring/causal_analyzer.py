"""Causal Attribution Layer - Determine WHY drift/anomaly occurred.

Prevents blocking releases during expected shifts (Diwali, new cities).
Enables targeted fixes instead of blanket rollback.
"""

from enum import Enum, auto
from dataclasses import dataclass
from typing import List, Optional
from datetime import datetime
import json


class RootCause(Enum):
    """Classification of root causes for quality signals."""

    SEASONAL_EVENT = auto()  # Diwali, Holi traffic spike
    DATA_DISTRIBUTION_SHIFT = auto()  # New city, different demographics
    MODEL_REGRESSION = auto()  # Model version degraded
    PIPELINE_LAG = auto()  # Data freshness issue
    INFRASTRUCTURE_ISSUE = auto()  # Redis, DB degradation
    CONFIGURATION_CHANGE = auto()  # Settings changed
    UNKNOWN = auto()


@dataclass
class QualitySignals:
    """Aggregated quality signals from monitoring."""

    drift_value: float = 0.0
    drift_critical: bool = False
    drift_warning: bool = False
    traffic_spike: float = 1.0
    slo_breached: bool = False
    slo_name: Optional[str] = None
    new_distribution_detected: bool = False
    new_city_onboarded: bool = False
    model_version_changed: bool = False
    accuracy_degraded: bool = False
    data_freshness_hours: float = 0.0
    latency_p99: float = 0.0
    error_rate: float = 0.0
    sample_size: int = 0
    anomalies: List[dict] = None

    def __post_init__(self):
        if self.anomalies is None:
            self.anomalies = []


@dataclass
class CausalReport:
    """Causal analysis of quality signals."""

    root_cause: RootCause
    confidence: float  # 0-1
    is_expected_pattern: bool
    contributing_factors: List[str]
    recommended_action: str
    explanation: str


class CausalAnalyzer:
    """Determine WHY drift/anomaly occurred."""

    def __init__(self, config_path: Optional[str] = None):
        self.festival_calendar = {
            "diwali": {"month": 10, "traffic_multiplier": 5.0, "duration_days": 5},
            "holi": {"month": 3, "traffic_multiplier": 3.0, "duration_days": 3},
            "eid": {"month": 4, "traffic_multiplier": 2.5, "duration_days": 2},
            "christmas": {"month": 12, "traffic_multiplier": 2.0, "duration_days": 3},
            "durga_puja": {"month": 9, "traffic_multiplier": 4.0, "duration_days": 5},
        }
        self.model_versions = {}  # Track deployed models
        self.config_path = config_path

        if config_path:
            self._load_config()

    def _load_config(self):
        """Load additional configuration if provided."""
        try:
            with open(self.config_path, "r") as f:
                config = json.load(f)
                self.festival_calendar.update(config.get("festivals", {}))
        except FileNotFoundError:
            pass

    async def analyze(self, signals: QualitySignals) -> CausalReport:
        """Analyze signals and determine root cause."""

        # Check 1: Seasonal event (highest priority - expected behavior)
        if self._is_seasonal_event(signals):
            return CausalReport(
                root_cause=RootCause.SEASONAL_EVENT,
                confidence=0.95,
                is_expected_pattern=True,
                contributing_factors=[
                    f"festival_traffic_spike: {signals.traffic_spike:.1f}x normal",
                    "expected_seasonal_behavior",
                ],
                recommended_action="proceed_with_monitoring",
                explanation="Traffic spike matches festival pattern - expected behavior",
            )

        # Check 2: Model regression
        if signals.model_version_changed and signals.accuracy_degraded:
            return CausalReport(
                root_cause=RootCause.MODEL_REGRESSION,
                confidence=0.92,
                is_expected_pattern=False,
                contributing_factors=["model_version_change", "accuracy_degradation"],
                recommended_action="rollback_model",
                explanation="Model version change correlated with accuracy drop",
            )

        # Check 3: Data distribution shift
        if signals.new_distribution_detected:
            if signals.new_city_onboarded:
                return CausalReport(
                    root_cause=RootCause.DATA_DISTRIBUTION_SHIFT,
                    confidence=0.85,
                    is_expected_pattern=True,
                    contributing_factors=[
                        "new_city_onboarding",
                        "data_distribution_change",
                    ],
                    recommended_action="alert_review",
                    explanation="New city data causing distribution shift - expected but needs monitoring",
                )
            else:
                return CausalReport(
                    root_cause=RootCause.DATA_DISTRIBUTION_SHIFT,
                    confidence=0.90,
                    is_expected_pattern=False,
                    contributing_factors=["unexpected_data_distribution_shift"],
                    recommended_action="investigate",
                    explanation="Unexpected data distribution change - potential pipeline issue",
                )

        # Check 4: Pipeline lag
        if signals.data_freshness_hours > 6:
            return CausalReport(
                root_cause=RootCause.PIPELINE_LAG,
                confidence=0.88,
                is_expected_pattern=False,
                contributing_factors=[
                    f"stale_data: {signals.data_freshness_hours:.1f}h old"
                ],
                recommended_action="alert_pipeline_team",
                explanation="Data freshness below threshold - pipeline lag detected",
            )

        # Check 5: Infrastructure issue
        if signals.slo_breached and signals.latency_p99 > 1000:
            return CausalReport(
                root_cause=RootCause.INFRASTRUCTURE_ISSUE,
                confidence=0.80,
                is_expected_pattern=False,
                contributing_factors=["high_latency", "slo_breach"],
                recommended_action="investigate_infrastructure",
                explanation="Latency spike suggests infrastructure degradation",
            )

        # Unknown cause
        return CausalReport(
            root_cause=RootCause.UNKNOWN,
            confidence=0.30,
            is_expected_pattern=False,
            contributing_factors=["unexplained_signals"],
            recommended_action="manual_investigation",
            explanation="Unable to determine root cause - manual investigation required",
        )

    def _is_seasonal_event(self, signals: QualitySignals) -> bool:
        """Check if signals indicate seasonal event."""
        current_month = datetime.now().month

        for festival, info in self.festival_calendar.items():
            # Check if within festival month
            if abs(current_month - info["month"]) <= 1:
                # Check if traffic spike matches expected multiplier
                if (
                    signals.traffic_spike >= info["traffic_multiplier"] * 0.8
                ):  # 80% threshold
                    return True

        return False

    def record_model_deployment(
        self, version: str, timestamp: Optional[datetime] = None
    ):
        """Record model deployment for regression tracking."""
        self.model_versions[version] = {
            "deployed_at": timestamp or datetime.now(),
            "accuracy_baseline": None,  # Set by external monitor
        }

    def get_active_model(self) -> Optional[str]:
        """Get currently active model version."""
        if not self.model_versions:
            return None
        # Return most recently deployed
        return max(self.model_versions.items(), key=lambda x: x[1]["deployed_at"])[0]


# Convenience function for direct usage
def analyze_signals(signals: QualitySignals) -> CausalReport:
    """Quick analysis without async."""
    import asyncio

    analyzer = CausalAnalyzer()
    return asyncio.run(analyzer.analyze(signals))

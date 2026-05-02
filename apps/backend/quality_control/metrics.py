"""Quality Control Metrics Endpoint

Prometheus metrics endpoint for quality control system.
Exposes all metrics for monitoring and alerting.
"""

from typing import Dict, Any
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class QualityMetricsExporter:
    """Export quality control metrics in Prometheus format."""

    def __init__(self, control_plane=None):
        self.control_plane = control_plane
        self.metric_prefix = "quality_control"

    def generate_metrics(self) -> str:
        """Generate Prometheus-formatted metrics."""
        lines = []

        # Counter: Total violations by severity
        lines.append(
            f"# HELP {self.metric_prefix}_violations_total Total quality violations"
        )
        lines.append(f"# TYPE {self.metric_prefix}_violations_total counter")

        if self.control_plane:
            severity_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
            for violation in self.control_plane.violations:
                severity_counts[violation.severity] = (
                    severity_counts.get(violation.severity, 0) + 1
                )

            for severity, count in severity_counts.items():
                lines.append(
                    f'{self.metric_prefix}_violations_total{{severity="{severity}"}} {count}'
                )

        # Gauge: Current system mode
        lines.append(
            f"\n# HELP {self.metric_prefix}_system_mode Current system mode (0=NORMAL, 1=DEGRADED, 2=EMERGENCY)"
        )
        lines.append(f"# TYPE {self.metric_prefix}_system_mode gauge")

        if self.control_plane:
            mode_value = {
                "NORMAL": 0,
                "DEGRADED": 1,
                "EMERGENCY": 2,
                "MAINTENANCE": 3,
            }.get(self.control_plane.current_mode.name, 0)
            lines.append(f"{self.metric_prefix}_system_mode {mode_value}")

        # Counter: Decisions by action type
        lines.append(
            f"\n# HELP {self.metric_prefix}_decisions_total Total control decisions"
        )
        lines.append(f"# TYPE {self.metric_prefix}_decisions_total counter")

        if self.control_plane:
            action_counts = {}
            for decision in self.control_plane.decisions:
                action = decision.action.name
                success = "true" if decision.success else "false"
                key = f"{action}_{success}"
                action_counts[key] = action_counts.get(key, 0) + 1

            for key, count in action_counts.items():
                action, success = key.rsplit("_", 1)
                lines.append(
                    f'{self.metric_prefix}_decisions_total{{action="{action}",success="{success}"}} {count}'
                )

        # Histogram: Evaluation duration
        lines.append(
            f"\n# HELP {self.metric_prefix}_evaluation_duration_seconds Time to evaluate quality"
        )
        lines.append(
            f"# TYPE {self.metric_prefix}_evaluation_duration_seconds histogram"
        )
        lines.append(
            f'{self.metric_prefix}_evaluation_duration_seconds_bucket{{le="0.1"}} 0'
        )
        lines.append(
            f'{self.metric_prefix}_evaluation_duration_seconds_bucket{{le="0.5"}} 0'
        )
        lines.append(
            f'{self.metric_prefix}_evaluation_duration_seconds_bucket{{le="1.0"}} 0'
        )
        lines.append(
            f'{self.metric_prefix}_evaluation_duration_seconds_bucket{{le="+Inf"}} 0'
        )
        lines.append(f"{self.metric_prefix}_evaluation_duration_seconds_sum 0")
        lines.append(f"{self.metric_prefix}_evaluation_duration_seconds_count 0")

        # Gauge: Policies registered
        lines.append(
            f"\n# HELP {self.metric_prefix}_policies_registered Number of registered policies"
        )
        lines.append(f"# TYPE {self.metric_prefix}_policies_registered gauge")

        if self.control_plane:
            lines.append(
                f"{self.metric_prefix}_policies_registered {len(self.control_plane.policies)}"
            )

        return "\n".join(lines)

    def get_health_status(self) -> Dict[str, Any]:
        """Get health status for health checks."""
        if not self.control_plane:
            return {"status": "unknown", "timestamp": datetime.now().isoformat()}

        return {
            "status": "healthy" if self.control_plane._running else "stopped",
            "mode": self.control_plane.current_mode.name,
            "policies": len(self.control_plane.policies),
            "violations": len(self.control_plane.violations),
            "decisions": len(self.control_plane.decisions),
            "timestamp": datetime.now().isoformat(),
        }

"""Analytics Report Generator.

Generates machine-readable chaos test reports with:
- Failure signals and trends
- Cascade paths and clusters
- SLO status
- Historical comparison
"""
import json
import time
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
from collections import defaultdict
from pathlib import Path

from tests.resilience.classifier import FailureClassification, FailureSignal
from tests.resilience.budget import SLOBudget, BudgetStatus


@dataclass
class FailureCluster:
    """A cluster of similar failures."""
    signature: str  # e.g., "db->cache timeout cascade"
    count: int
    first_seen: float
    last_seen: float
    affected_services: List[str]
    
    def to_dict(self) -> Dict:
        return {
            "signature": self.signature,
            "count": self.count,
            "first_seen": self.first_seen,
            "last_seen": self.last_seen,
            "affected_services": self.affected_services
        }


@dataclass
class ChaosReport:
    """Complete chaos test report."""
    timestamp: str
    summary: Dict[str, Any]
    signals: Dict[str, Dict]
    clusters: List[FailureCluster]
    slo_status: Dict[str, Dict]
    classifications: List[FailureClassification] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict:
        return {
            "timestamp": self.timestamp,
            "summary": self.summary,
            "signals": self.signals,
            "clusters": [c.to_dict() for c in self.clusters],
            "slo_status": self.slo_status,
            "classifications": [c.to_dict() for c in self.classifications],
            "recommendations": self.recommendations
        }
    
    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, default=str)
    
    def save(self, path: str):
        """Save report to JSON file."""
        with open(path, 'w') as f:
            f.write(self.to_json())


class ReportGenerator:
    """Generate chaos test analytics reports."""
    
    def __init__(self, output_dir: str = "chaos-reports"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self._history: List[ChaosReport] = []
    
    def generate(
        self,
        test_results: List[Dict],
        classifications: List[FailureClassification],
        budget: SLOBudget
    ) -> ChaosReport:
        """Generate complete chaos test report."""
        # Build summary
        summary = self._build_summary(test_results)
        
        # Aggregate signals
        signals = self._aggregate_signals(classifications)
        
        # Find clusters
        clusters = self._find_clusters(classifications)
        
        # Get SLO status
        slo_status = self._get_slo_status(budget)
        
        # Generate recommendations
        recommendations = self._generate_recommendations(classifications, clusters)
        
        report = ChaosReport(
            timestamp=self._format_timestamp(),
            summary=summary,
            signals=signals,
            clusters=clusters,
            slo_status=slo_status,
            classifications=classifications,
            recommendations=recommendations
        )
        
        # Store for trend analysis
        self._history.append(report)
        
        return report
    
    def _build_summary(self, test_results: List[Dict]) -> Dict:
        """Build test run summary."""
        total = len(test_results)
        passed = sum(1 for r in test_results if r.get("status") == "passed")
        failed = total - passed
        
        # Calculate duration stats
        durations = [r.get("duration_ms", 0) for r in test_results if r.get("duration_ms")]
        
        return {
            "total_tests": total,
            "passed": passed,
            "failed": failed,
            "failure_rate": round(failed / total, 3) if total > 0 else 0.0,
            "duration_ms": {
                "p50": self._percentile(durations, 50) if durations else 0,
                "p95": self._percentile(durations, 95) if durations else 0,
                "max": max(durations) if durations else 0
            }
        }
    
    def _aggregate_signals(self, classifications: List[FailureClassification]) -> Dict:
        """Aggregate failure signals across all classifications."""
        signal_counts = defaultdict(lambda: {"count": 0, "services": set()})
        
        for classification in classifications:
            for signal in classification.signals:
                signal_counts[signal.name]["count"] += 1
                signal_counts[signal.name]["services"].update(
                    classification.affected_services
                )
        
        # Calculate trends
        signals = {}
        for signal_name, data in signal_counts.items():
            trend = self._calculate_signal_trend(signal_name, data["count"])
            
            signals[signal_name] = {
                "count": data["count"],
                "trend": trend,
                "affected_services": list(data["services"])
            }
        
        return signals
    
    def _calculate_signal_trend(self, signal_name: str, current_count: int) -> str:
        """Calculate trend for a signal based on history."""
        if len(self._history) < 2:
            return "stable"
        
        # Get previous counts for this signal
        prev_counts = []
        for report in self._history[-5:]:
            prev_count = report.signals.get(signal_name, {}).get("count", 0)
            prev_counts.append(prev_count)
        
        if not prev_counts:
            return "stable"
        
        avg_prev = sum(prev_counts) / len(prev_counts)
        
        if avg_prev == 0:
            return "new" if current_count > 0 else "stable"
        
        change = (current_count - avg_prev) / avg_prev
        
        if change > 0.2:
            return f"+{change:.0%}"
        elif change < -0.2:
            return f"{change:.0%}"
        else:
            return "stable"
    
    def _find_clusters(self, classifications: List[FailureClassification]) -> List[FailureCluster]:
        """Find clusters of similar failures."""
        # Group by root cause + cascade path signature
        cluster_map = defaultdict(lambda: {
            "count": 0,
            "first_seen": float('inf'),
            "last_seen": 0,
            "services": set()
        })
        
        for classification in classifications:
            # Create signature from root cause + cascade path
            root = classification.root_cause
            path = "->".join(classification.cascade_path) if classification.cascade_path else "single"
            signature = f"{root} {path}"
            
            cluster = cluster_map[signature]
            cluster["count"] += 1
            cluster["first_seen"] = min(cluster["first_seen"], time.time())
            cluster["last_seen"] = max(cluster["last_seen"], time.time())
            cluster["services"].update(classification.affected_services)
        
        # Convert to clusters
        clusters = []
        for signature, data in cluster_map.items():
            if data["count"] >= 2:  # Only clusters with 2+ occurrences
                clusters.append(FailureCluster(
                    signature=signature,
                    count=data["count"],
                    first_seen=data["first_seen"],
                    last_seen=data["last_seen"],
                    affected_services=list(data["services"])
                ))
        
        # Sort by count descending
        clusters.sort(key=lambda c: c.count, reverse=True)
        
        return clusters[:10]  # Top 10 clusters
    
    def _get_slo_status(self, budget: SLOBudget) -> Dict:
        """Get current SLO budget status."""
        summary = budget.get_summary()
        
        if "current_status" not in summary:
            return {"status": "no_data"}
        
        return {
            "window_duration_seconds": summary.get("window_duration", 0),
            "checks_count": summary.get("total_checks", 0),
            "slos": summary["current_status"]
        }
    
    def _generate_recommendations(
        self,
        classifications: List[FailureClassification],
        clusters: List[FailureCluster]
    ) -> List[str]:
        """Generate actionable recommendations."""
        recommendations = []
        
        # Check for cascade patterns
        cascade_count = sum(
            1 for c in classifications 
            if FailureSignal.CASCADE in c.signals
        )
        if cascade_count > 2:
            recommendations.append(
                f"HIGH: {cascade_count} cascade failures detected. "
                "Consider implementing circuit breakers."
            )
        
        # Check for retry storms
        retry_count = sum(
            1 for c in classifications
            if FailureSignal.RETRY_STORM in c.signals
        )
        if retry_count > 1:
            recommendations.append(
                f"MEDIUM: {retry_count} retry storms detected. "
                "Review backoff strategy and add jitter."
            )
        
        # Check for invariant breaches
        invariant_count = sum(
            1 for c in classifications
            if FailureSignal.INVARIANT_BREACH in c.signals
        )
        if invariant_count > 0:
            recommendations.append(
                f"CRITICAL: {invariant_count} invariant breaches detected. "
                "Data integrity at risk."
            )
        
        # Check for repeated clusters
        for cluster in clusters[:3]:
            if cluster.count >= 3:
                recommendations.append(
                    f"MEDIUM: Recurring failure pattern: '{cluster.signature}'. "
                    f"Seen {cluster.count} times."
                )
        
        return recommendations
    
    def _format_timestamp(self) -> str:
        """Format current timestamp."""
        from datetime import datetime
        return datetime.now().isoformat()
    
    def _percentile(self, values: List[float], p: float) -> float:
        """Calculate percentile."""
        if not values:
            return 0.0
        sorted_vals = sorted(values)
        k = (len(sorted_vals) - 1) * p / 100
        f = int(k)
        c = f + 1 if f + 1 < len(sorted_vals) else f
        
        if f == c:
            return sorted_vals[f]
        
        return sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f)
    
    def save_report(self, report: ChaosReport, filename: Optional[str] = None):
        """Save report to file."""
        if filename is None:
            filename = f"chaos-report-{int(time.time())}.json"
        
        filepath = self.output_dir / filename
        report.save(str(filepath))
        return str(filepath)
    
    def compare_with_previous(self, current: ChaosReport) -> Dict:
        """Compare current report with previous run."""
        if len(self._history) < 2:
            return {"comparison": "no_previous_data"}
        
        previous = self._history[-2]
        
        return {
            "failure_rate_change": round(
                current.summary["failure_rate"] - previous.summary["failure_rate"],
                3
            ),
            "new_signals": [
                s for s in current.signals
                if s not in previous.signals
            ],
            "resolved_signals": [
                s for s in previous.signals
                if s not in current.signals
            ],
            "new_clusters": [
                c.signature for c in current.clusters
                if c.signature not in [pc.signature for pc in previous.clusters]
            ]
        }


# Global report generator instance
_report_generator: Optional[ReportGenerator] = None


def get_report_generator(output_dir: str = "chaos-reports") -> ReportGenerator:
    """Get or create global report generator."""
    global _report_generator
    if _report_generator is None:
        _report_generator = ReportGenerator(output_dir)
    return _report_generator

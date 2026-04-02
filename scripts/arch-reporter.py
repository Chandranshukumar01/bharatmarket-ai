#!/usr/bin/env python3
"""
Architecture Violation Reporter for BharatMarket AI

2026 Standard: Generates metrics and reports on architecture compliance.
Exports data for dashboards, tracking trends over time.

Usage:
    python scripts/arch-reporter.py --format json --output report.json
    python scripts/arch-reporter.py --metrics --prometheus
    python scripts/arch-reporter.py --trend-analysis
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any


@dataclass
class ViolationMetrics:
    """Architecture violation metrics."""
    timestamp: str
    total_violations: int
    by_category: Dict[str, int]
    by_severity: Dict[str, int]
    compliance_score: float  # 0-100
    files_affected: int
    total_files_scanned: int


class ArchitectureReporter:
    """Generate architecture compliance reports and metrics."""
    
    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.history_file = project_root / ".arch-history.json"
        
    def run_linter(self) -> Dict[str, Any]:
        """Run the architecture linter and parse results."""
        linter_path = self.project_root / "scripts" / "arch-lint.py"
        
        try:
            result = subprocess.run(
                [sys.executable, str(linter_path), "--scan", "backend/", "--format", "json"],
                capture_output=True,
                text=True,
                check=True
            )
            return json.loads(result.stdout)
        except subprocess.CalledProcessError as e:
            # Linter returns non-zero when violations found
            try:
                return json.loads(e.stdout)
            except json.JSONDecodeError:
                return {"violations": [], "error": e.stderr}
        except Exception as e:
            return {"violations": [], "error": str(e)}
    
    def generate_metrics(self) -> ViolationMetrics:
        """Generate violation metrics from linter output."""
        lint_result = self.run_linter()
        violations = lint_result.get("violations", [])
        
        # Count by category
        by_category: Dict[str, int] = {}
        by_severity: Dict[str, int] = {"error": 0, "warning": 0, "info": 0}
        files_affected = set()
        
        for v in violations:
            category = v.get("rule", "UNKNOWN")
            by_category[category] = by_category.get(category, 0) + 1
            
            severity = v.get("severity", "error")
            by_severity[severity] = by_severity.get(severity, 0) + 1
            
            files_affected.add(v.get("file", ""))
        
        # Count total Python files
        backend_dir = self.project_root / "backend"
        total_files = len(list(backend_dir.rglob("*.py")))
        
        # Calculate compliance score (100 - error rate)
        if total_files > 0:
            error_rate = (by_severity.get("error", 0) / total_files) * 100
            compliance_score = max(0, 100 - error_rate * 10)  # Penalize errors heavily
        else:
            compliance_score = 100.0
        
        return ViolationMetrics(
            timestamp=datetime.utcnow().isoformat(),
            total_violations=len(violations),
            by_category=by_category,
            by_severity=by_severity,
            compliance_score=compliance_score,
            files_affected=len(files_affected),
            total_files_scanned=total_files
        )
    
    def save_to_history(self, metrics: ViolationMetrics) -> None:
        """Save metrics to history file for trend analysis."""
        history = []
        
        if self.history_file.exists():
            try:
                history = json.loads(self.history_file.read_text())
            except json.JSONDecodeError:
                history = []
        
        # Keep only last 30 entries (about a month of daily runs)
        history = history[-29:]
        history.append(asdict(metrics))
        
        self.history_file.write_text(json.dumps(history, indent=2))
    
    def trend_analysis(self) -> Dict[str, Any]:
        """Analyze trends over time."""
        if not self.history_file.exists():
            return {"error": "No history available"}
        
        try:
            history = json.loads(self.history_file.read_text())
        except json.JSONDecodeError:
            return {"error": "Invalid history file"}
        
        if len(history) < 2:
            return {"message": "Need more data points for trend analysis"}
        
        # Calculate trends
        first = history[0]
        latest = history[-1]
        
        violation_trend = latest["total_violations"] - first["total_violations"]
        compliance_trend = latest["compliance_score"] - first["compliance_score"]
        
        return {
            "data_points": len(history),
            "first_scan": first["timestamp"],
            "latest_scan": latest["timestamp"],
            "violation_change": violation_trend,
            "compliance_change": compliance_trend,
            "trend_direction": "improving" if violation_trend <= 0 else "degrading",
            "current_score": latest["compliance_score"],
        }
    
    def prometheus_metrics(self, metrics: ViolationMetrics) -> str:
        """Generate Prometheus-compatible metrics."""
        lines = [
            "# HELP architecture_violations_total Total number of architecture violations",
            "# TYPE architecture_violations_total gauge",
            f'architecture_violations_total{{category="all"}} {metrics.total_violations}',
            "",
            "# HELP architecture_violations_by_category Violations by category",
            "# TYPE architecture_violations_by_category gauge",
        ]
        
        for category, count in metrics.by_category.items():
            lines.append(f'architecture_violations_by_category{{category="{category}"}} {count}')
        
        lines.extend([
            "",
            "# HELP architecture_compliance_score Overall compliance score (0-100)",
            "# TYPE architecture_compliance_score gauge",
            f"architecture_compliance_score {metrics.compliance_score}",
            "",
            "# HELP architecture_files_affected Number of files with violations",
            "# TYPE architecture_files_affected gauge",
            f"architecture_files_affected {metrics.files_affected}",
            "",
            "# HELP architecture_files_total Total files scanned",
            "# TYPE architecture_files_total gauge",
            f"architecture_files_total {metrics.total_files_scanned}",
        ])
        
        return '\n'.join(lines)
    
    def generate_report(self, format: str = "text", metrics: ViolationMetrics = None) -> str:
        """Generate formatted report."""
        if metrics is None:
            metrics = self.generate_metrics()
        
        if format == "json":
            return json.dumps(asdict(metrics), indent=2)
        
        elif format == "prometheus":
            return self.prometheus_metrics(metrics)
        
        else:  # text format
            lines = [
                f"{'='*80}",
                "Architecture Compliance Report",
                f"Generated: {metrics.timestamp}",
                f"{'='*80}",
                "",
                f"Compliance Score: {metrics.compliance_score:.1f}/100",
                f"Total Violations: {metrics.total_violations}",
                f"Files Affected: {metrics.files_affected}/{metrics.total_files_scanned}",
                "",
                "By Severity:",
            ]
            
            for severity, count in metrics.by_severity.items():
                emoji = {"error": "❌", "warning": "⚠️", "info": "ℹ️"}.get(severity, "•")
                lines.append(f"  {emoji} {severity.upper()}: {count}")
            
            if metrics.by_category:
                lines.extend(["", "By Category:"])
                for category, count in metrics.by_category.items():
                    lines.append(f"  • {category}: {count}")
            
            # Trend analysis
            trend = self.trend_analysis()
            if "trend_direction" in trend:
                lines.extend([
                    "",
                    "Trend Analysis:",
                    f"  Direction: {trend['trend_direction'].upper()}",
                    f"  Violation Change: {trend['violation_change']:+d}",
                    f"  Compliance Change: {trend['compliance_change']:+.1f}",
                ])
            
            lines.extend([
                "",
                f"{'='*80}",
            ])
            
            return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Architecture Violation Reporter for BharatMarket AI"
    )
    
    parser.add_argument("--format", choices=["text", "json", "prometheus"], default="text")
    parser.add_argument("--output", type=Path, help="Output file")
    parser.add_argument("--metrics", action="store_true", help="Generate metrics only")
    parser.add_argument("--trend-analysis", action="store_true", help="Show trend analysis")
    parser.add_argument("--save-history", action="store_true", help="Save to history")
    parser.add_argument("--project-root", type=Path, default=Path("."))
    
    args = parser.parse_args()
    
    reporter = ArchitectureReporter(args.project_root)
    
    if args.trend_analysis:
        trend = reporter.trend_analysis()
        print(json.dumps(trend, indent=2))
        return
    
    # Generate metrics
    metrics = reporter.generate_metrics()
    
    # Save to history if requested
    if args.save_history:
        reporter.save_to_history(metrics)
    
    # Generate report
    report = reporter.generate_report(args.format, metrics)
    
    # Output
    if args.output:
        args.output.write_text(report)
        print(f"Report written to {args.output}")
    else:
        print(report)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""CI/CD pipeline health monitoring.

Tracks pipeline metrics and alerts on degradation.
Part of Continuous Reliability - ensures delivery process health.
"""

import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict


@dataclass
class PipelineMetrics:
    """Metrics for a single pipeline run."""
    timestamp: str
    build_id: str
    branch: str
    commit_hash: str
    duration_seconds: float
    tests_passed: int
    tests_failed: int
    tests_skipped: int
    success: bool
    stage: str  # 'unit', 'integration', 'quality_gates', 'deploy'


class CIHealthMonitor:
    """Monitor CI/CD pipeline health."""
    
    def __init__(self, data_dir: str = "./ci_health_data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
        self.metrics_file = self.data_dir / "pipeline_metrics.json"
        
        self.metrics: List[PipelineMetrics] = []
        self._load_metrics()
    
    def _load_metrics(self):
        """Load historical metrics."""
        if self.metrics_file.exists():
            with open(self.metrics_file) as f:
                data = json.load(f)
                self.metrics = [PipelineMetrics(**m) for m in data]
    
    def _save_metrics(self):
        """Save metrics to disk."""
        with open(self.metrics_file, 'w') as f:
            json.dump([asdict(m) for m in self.metrics], f, indent=2)
    
    def record_build(
        self,
        build_id: str,
        branch: str,
        commit_hash: str,
        duration_seconds: float,
        tests_passed: int,
        tests_failed: int,
        tests_skipped: int,
        success: bool,
        stage: str
    ):
        """Record a pipeline run."""
        metric = PipelineMetrics(
            timestamp=datetime.utcnow().isoformat(),
            build_id=build_id,
            branch=branch,
            commit_hash=commit_hash,
            duration_seconds=duration_seconds,
            tests_passed=tests_passed,
            tests_failed=tests_failed,
            tests_skipped=tests_skipped,
            success=success,
            stage=stage
        )
        
        self.metrics.append(metric)
        self._save_metrics()
        
        # Check for degradation
        self._check_degradation(metric)
    
    def _check_degradation(self, metric: PipelineMetrics):
        """Check if this build shows degradation."""
        alerts = []
        
        # Check duration (should be < 10 min)
        if metric.duration_seconds > 600:
            alerts.append(f"⚠️ Build duration high: {metric.duration_seconds/60:.1f}min")
        
        # Check failure rate in last 10 builds
        recent = self.metrics[-10:]
        if len(recent) >= 5:
            failure_rate = sum(1 for m in recent if not m.success) / len(recent)
            if failure_rate > 0.2:  # >20% failure rate
                alerts.append(f"🚨 High failure rate: {failure_rate:.0%} in last {len(recent)} builds")
        
        # Check test flakiness (passing then failing same tests)
        if metric.tests_failed > 0:
            alerts.append(f"❌ {metric.tests_failed} tests failed")
        
        if alerts:
            print(f"\n📊 CI Health Alert for build {metric.build_id}:")
            for alert in alerts:
                print(f"   {alert}")
    
    def get_health_report(self, days: int = 7) -> Dict:
        """Generate health report for last N days."""
        cutoff = datetime.utcnow() - timedelta(days=days)
        recent = [m for m in self.metrics if datetime.fromisoformat(m.timestamp) > cutoff]
        
        if not recent:
            return {"status": "no_data", "message": "No builds in last 7 days"}
        
        total_builds = len(recent)
        successful = sum(1 for m in recent if m.success)
        failed = total_builds - successful
        
        avg_duration = sum(m.duration_seconds for m in recent) / total_builds
        
        # Duration trend
        if len(recent) >= 10:
            first_half = recent[:len(recent)//2]
            second_half = recent[len(recent)//2:]
            
            first_avg = sum(m.duration_seconds for m in first_half) / len(first_half)
            second_avg = sum(m.duration_seconds for m in second_half) / len(second_half)
            
            duration_trend = "improving" if second_avg < first_avg else "degrading"
        else:
            duration_trend = "insufficient_data"
        
        return {
            "period": f"Last {days} days",
            "total_builds": total_builds,
            "successful": successful,
            "failed": failed,
            "success_rate": successful / total_builds,
            "avg_duration_seconds": avg_duration,
            "avg_duration_minutes": avg_duration / 60,
            "duration_trend": duration_trend,
            "status": "healthy" if successful / total_builds > 0.9 and avg_duration < 600 else "degraded"
        }
    
    def print_report(self):
        """Print health report."""
        report = self.get_health_report()
        
        print("\n" + "="*60)
        print("🔧 CI/CD PIPELINE HEALTH REPORT")
        print("="*60)
        
        if report.get("status") == "no_data":
            print(f"\n{report['message']}")
            print("="*60)
            return
        
        print(f"\n📅 Period: {report['period']}")
        print(f"📊 Total Builds: {report['total_builds']}")
        print(f"✅ Successful: {report['successful']}")
        print(f"❌ Failed: {report['failed']}")
        print(f"📈 Success Rate: {report['success_rate']:.1%}")
        print(f"⏱️  Avg Duration: {report['avg_duration_minutes']:.1f} minutes")
        print(f"📉 Duration Trend: {report['duration_trend']}")
        
        status_emoji = "✅" if report['status'] == "healthy" else "⚠️"
        print(f"\n{status_emoji} Overall Status: {report['status'].upper()}")
        
        print("="*60)


def main():
    """CLI for CI health monitoring."""
    import argparse
    
    parser = argparse.ArgumentParser(description="CI/CD Health Monitor")
    parser.add_argument("--record", action="store_true", help="Record a build")
    parser.add_argument("--build-id", help="Build identifier")
    parser.add_argument("--branch", default="main", help="Git branch")
    parser.add_argument("--commit", help="Commit hash")
    parser.add_argument("--duration", type=float, help="Build duration in seconds")
    parser.add_argument("--passed", type=int, default=0, help="Tests passed")
    parser.add_argument("--failed", type=int, default=0, help="Tests failed")
    parser.add_argument("--skipped", type=int, default=0, help="Tests skipped")
    parser.add_argument("--success", action="store_true", help="Build succeeded")
    parser.add_argument("--stage", default="unit", help="Pipeline stage")
    parser.add_argument("--report", action="store_true", help="Generate report")
    
    args = parser.parse_args()
    
    monitor = CIHealthMonitor()
    
    if args.record:
        monitor.record_build(
            build_id=args.build_id or f"build_{int(time.time())}",
            branch=args.branch,
            commit_hash=args.commit or "unknown",
            duration_seconds=args.duration or 0,
            tests_passed=args.passed,
            tests_failed=args.failed,
            tests_skipped=args.skipped,
            success=args.success,
            stage=args.stage
        )
        print(f"✅ Build recorded: {args.build_id}")
    
    if args.report:
        monitor.print_report()


if __name__ == "__main__":
    main()

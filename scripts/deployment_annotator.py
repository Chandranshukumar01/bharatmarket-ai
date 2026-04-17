#!/usr/bin/env python3
"""Deployment annotation system for correlating deployments with metrics.

Tags deployments in monitoring dashboards and tracks deployment impact.
"""

import json
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict


@dataclass
class Deployment:
    """Deployment record."""
    version: str
    commit_hash: str
    branch: str
    deployed_at: str
    deployed_by: str
    changes_summary: str
    deployment_type: str  # 'canary', 'full', 'hotfix', 'rollback'
    baseline_metrics: Dict  # Metrics snapshot at deploy time


class DeploymentAnnotator:
    """Annotate deployments and correlate with metrics."""
    
    def __init__(self, data_dir: str = "./monitoring_data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
        self.deployments_file = self.data_dir / "deployments.json"
        
        self.deployments: List[Deployment] = []
        self._load_data()
    
    def _load_data(self):
        """Load deployment history."""
        if self.deployments_file.exists():
            with open(self.deployments_file) as f:
                data = json.load(f)
                self.deployments = [Deployment(**d) for d in data]
    
    def _save_data(self):
        """Save deployment history."""
        with open(self.deployments_file, 'w') as f:
            json.dump([asdict(d) for d in self.deployments], f, indent=2)
    
    def _get_current_metrics(self) -> Dict:
        """Get current metrics snapshot."""
        try:
            from monitoring.metrics import metrics
            snapshot = metrics.snapshot()
            return {
                "error_rate": snapshot.system['error_rate'],
                "p95_latency": snapshot.system['latency_percentiles']['p95'],
                "cache_hit_rate": snapshot.cache['hit_rate'],
                "circuit_state": snapshot.circuit_breaker['state'],
                "timestamp": datetime.utcnow().isoformat()
            }
        except Exception as e:
            return {"error": str(e), "timestamp": datetime.utcnow().isoformat()}
    
    def _get_git_info(self) -> Dict:
        """Get git commit and branch info."""
        try:
            commit = subprocess.check_output(
                ["git", "rev-parse", "--short", "HEAD"],
                cwd=self.data_dir.parent
            ).decode().strip()
            
            branch = subprocess.check_output(
                ["git", "rev-parse", "--abbrev-ref", "HEAD"],
                cwd=self.data_dir.parent
            ).decode().strip()
            
            return {"commit": commit, "branch": branch}
        except:
            return {"commit": "unknown", "branch": "unknown"}
    
    def record_deployment(
        self,
        version: str,
        changes_summary: str,
        deployment_type: str = "full",
        deployed_by: str = "unknown"
    ) -> Deployment:
        """Record a deployment."""
        git_info = self._get_git_info()
        baseline = self._get_current_metrics()
        
        deployment = Deployment(
            version=version,
            commit_hash=git_info["commit"],
            branch=git_info["branch"],
            deployed_at=datetime.utcnow().isoformat(),
            deployed_by=deployed_by,
            changes_summary=changes_summary,
            deployment_type=deployment_type,
            baseline_metrics=baseline
        )
        
        self.deployments.append(deployment)
        self._save_data()
        
        print(f"✅ Deployment recorded: {version}")
        print(f"   Commit: {deployment.commit_hash}")
        print(f"   Baseline error rate: {baseline.get('error_rate', 'N/A')}")
        
        return deployment
    
    def get_deployments_since(self, hours: int = 24) -> List[Deployment]:
        """Get deployments in last N hours."""
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        return [
            d for d in self.deployments
            if datetime.fromisoformat(d.deployed_at) > cutoff
        ]
    
    def correlate_with_anomaly(self, anomaly_time: str) -> Optional[Deployment]:
        """Find deployment closest to an anomaly."""
        anomaly_dt = datetime.fromisoformat(anomaly_time)
        
        # Find deployment within 1 hour before anomaly
        for d in reversed(self.deployments):
            deploy_dt = datetime.fromisoformat(d.deployed_at)
            time_diff = (anomaly_dt - deploy_dt).total_seconds() / 3600
            
            if 0 < time_diff < 1:  # Deployed within 1 hour before anomaly
                return d
        
        return None
    
    def print_deployment_timeline(self, hours: int = 168):  # 7 days
        """Print deployment timeline with metrics."""
        recent = self.get_deployments_since(hours)
        
        print("\n" + "="*60)
        print("📦 DEPLOYMENT TIMELINE")
        print("="*60)
        
        if not recent:
            print("\nNo deployments in last 7 days")
            print("="*60)
            return
        
        for d in recent:
            emoji = {
                "canary": "🐤",
                "full": "🚀",
                "hotfix": "🔥",
                "rollback": "⏪"
            }.get(d.deployment_type, "📦")
            
            print(f"\n{emoji} {d.version} ({d.deployment_type.upper()})")
            print(f"  Time: {d.deployed_at[:16]}")
            print(f"  Commit: {d.commit_hash}")
            print(f"  By: {d.deployed_by}")
            print(f"  Changes: {d.changes_summary}")
            
            baseline = d.baseline_metrics
            if 'error_rate' in baseline:
                print(f"  Baseline metrics:")
                print(f"    Error rate: {baseline['error_rate']:.2%}")
                print(f"    P95 latency: {baseline['p95_latency']:.1f}ms")
                print(f"    Cache hit: {baseline['cache_hit_rate']:.1%}")
        
        print("="*60)
    
    def export_for_grafana(self) -> List[Dict]:
        """Export deployments in Grafana annotation format."""
        return [
            {
                "time": int(datetime.fromisoformat(d.deployed_at).timestamp() * 1000),
                "text": f"{d.deployment_type.upper()}: {d.version}",
                "tags": ["deployment", d.deployment_type, d.branch],
                "dashboardId": 1,  # Assuming dashboard ID 1
                "panelId": 0  # All panels
            }
            for d in self.deployments
        ]
    
    def print_deployment_stats(self):
        """Print deployment statistics."""
        if not self.deployments:
            print("\nNo deployments recorded")
            return
        
        print("\n" + "="*60)
        print("📊 DEPLOYMENT STATISTICS")
        print("="*60)
        
        total = len(self.deployments)
        by_type = {}
        by_branch = {}
        
        for d in self.deployments:
            by_type[d.deployment_type] = by_type.get(d.deployment_type, 0) + 1
            by_branch[d.branch] = by_branch.get(d.branch, 0) + 1
        
        print(f"\nTotal deployments: {total}")
        
        print("\nBy type:")
        for t, count in sorted(by_type.items()):
            print(f"  {t}: {count}")
        
        print("\nBy branch:")
        for b, count in sorted(by_branch.items(), key=lambda x: -x[1])[:5]:
            print(f"  {b}: {count}")
        
        # Recent frequency
        last_30_days = len(self.get_deployments_since(hours=24*30))
        avg_per_week = last_30_days / 4.3
        
        print(f"\nLast 30 days: {last_30_days} deployments")
        print(f"Average: {avg_per_week:.1f} per week")
        
        print("="*60)


def main():
    """CLI for deployment annotation."""
    import argparse
    from datetime import timedelta
    
    parser = argparse.ArgumentParser(description="Deployment Annotator")
    parser.add_argument("--record", action="store_true", help="Record deployment")
    parser.add_argument("--version", help="Version string (e.g., v2.0.1)")
    parser.add_argument("--changes", help="Summary of changes")
    parser.add_argument("--type", default="full", choices=["canary", "full", "hotfix", "rollback"], help="Deployment type")
    parser.add_argument("--by", default="unknown", help="Deployed by")
    parser.add_argument("--timeline", action="store_true", help="Show timeline")
    parser.add_argument("--stats", action="store_true", help="Show statistics")
    parser.add_argument("--export-grafana", action="store_true", help="Export for Grafana")
    
    args = parser.parse_args()
    
    annotator = DeploymentAnnotator()
    
    if args.record:
        if not args.version or not args.changes:
            print("❌ --version and --changes required for --record")
            return
        
        annotator.record_deployment(
            version=args.version,
            changes_summary=args.changes,
            deployment_type=args.type,
            deployed_by=args.by
        )
    
    if args.timeline:
        annotator.print_deployment_timeline()
    
    if args.stats:
        annotator.print_deployment_stats()
    
    if args.export_grafana:
        annotations = annotator.export_for_grafana()
        print(json.dumps(annotations[-10:], indent=2))  # Last 10
    
    if not any([args.record, args.timeline, args.stats, args.export_grafana]):
        parser.print_help()


if __name__ == "__main__":
    main()

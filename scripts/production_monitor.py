#!/usr/bin/env python3
"""Production monitoring and alerting system for BharatMarket AI.

Operational component of Continuous Reliability Mode.
Monitors metrics, detects anomalies, triggers alerts.
"""

import asyncio
import time
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass

# Add project to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from monitoring.metrics import metrics


@dataclass
class AlertThreshold:
    """Threshold configuration for alerting."""
    metric: str
    operator: str  # '>', '<', '=='
    value: float
    duration_minutes: int
    severity: str  # 'warning', 'critical'


class ProductionMonitor:
    """Continuous production monitoring system."""
    
    def __init__(self, check_interval_seconds: int = 60):
        self.check_interval = check_interval_seconds
        self.running = False
        
        # Alert thresholds
        self.thresholds = [
            AlertThreshold("circuit_rejections", ">", 10, 5, "warning"),
            AlertThreshold("error_rate", ">", 0.1, 5, "critical"),
            AlertThreshold("latency_p95", ">", 100, 10, "warning"),
            AlertThreshold("cache_hit_rate", "<", 0.5, 15, "warning"),
        ]
        
        # Alert history
        self.alert_history: List[Dict] = []
        self.violation_counts: Dict[str, int] = {}
    
    async def start_monitoring(self):
        """Start continuous monitoring loop."""
        self.running = True
        print(f"[{datetime.now()}] Production monitoring started")
        print(f"  Check interval: {self.check_interval}s")
        print(f"  Thresholds: {len(self.thresholds)} configured\n")
        
        while self.running:
            await self._check_metrics()
            await asyncio.sleep(self.check_interval)
    
    def stop_monitoring(self):
        """Stop monitoring loop."""
        self.running = False
        print(f"\n[{datetime.now()}] Monitoring stopped")
    
    async def _check_metrics(self):
        """Check current metrics against thresholds with traffic-based conditions."""
        snapshot = metrics.snapshot()
        
        # Only alert if we have meaningful traffic (>100 requests)
        total_requests = snapshot.system['request_count']
        if total_requests < 100:
            # Skip alerts during cold start / low traffic
            return
        
        # Check circuit breaker (always check - critical)
        if snapshot.circuit_breaker['rejections'] > 10:
            await self._trigger_alert(
                "circuit_stuck_open",
                f"Circuit breaker rejecting requests: {snapshot.circuit_breaker['rejections']} rejections",
                "warning"
            )
        
        # Check error rate (only if we have errors)
        if snapshot.system['error_count'] > 10 and snapshot.system['error_rate'] > 0.1:
            await self._trigger_alert(
                "high_error_rate",
                f"Error rate elevated: {snapshot.system['error_rate']:.1%} ({snapshot.system['error_count']} errors)",
                "critical"
            )
        
        # Check latency (only with sufficient samples)
        if total_requests > 1000:
            p95 = snapshot.system['latency_percentiles']['p95']
            if p95 > 100:
                await self._trigger_alert(
                    "high_latency",
                    f"P95 latency high: {p95:.1f}ms (n={total_requests})",
                    "warning"
                )
        
        # Check cache hit rate (only if cache has been used significantly)
        cache_hits = snapshot.cache['hits']
        cache_misses = snapshot.cache['misses']
        total_cache_ops = cache_hits + cache_misses
        
        if total_cache_ops > 100:  # Only alert if cache has real usage
            hit_rate = snapshot.cache['hit_rate']
            if hit_rate < 0.5:
                await self._trigger_alert(
                    "low_cache_hit_rate",
                    f"Cache hit rate low: {hit_rate:.1%} (ops={total_cache_ops})",
                    "warning"
                )
    
    async def _trigger_alert(self, alert_id: str, message: str, severity: str):
        """Trigger an alert."""
        # Deduplicate alerts (don't spam)
        if alert_id in self.violation_counts:
            self.violation_counts[alert_id] += 1
            # Only alert every 5th violation to avoid spam
            if self.violation_counts[alert_id] % 5 != 1:
                return
        else:
            self.violation_counts[alert_id] = 1
        
        alert = {
            "timestamp": datetime.now().isoformat(),
            "id": alert_id,
            "severity": severity,
            "message": message,
            "violation_count": self.violation_counts[alert_id]
        }
        
        self.alert_history.append(alert)
        
        # Print alert (in production, this would page/SMS/Slack)
        emoji = "🔴" if severity == "critical" else "⚠️"
        print(f"[{datetime.now()}] {emoji} ALERT ({severity.upper()}): {message}")
        
        # Recommend action
        await self._recommend_action(alert_id, severity)
    
    async def _recommend_action(self, alert_id: str, severity: str):
        """Recommend corrective action."""
        actions = {
            "circuit_stuck_open": "Check external service health, verify recovery timeout config",
            "high_error_rate": "Review recent deployments, check error logs for patterns",
            "high_latency": "Scale resources, review slow queries, check resource limits",
            "low_cache_hit_rate": "Review cache size, check eviction policy, verify cache warming"
        }
        
        if alert_id in actions:
            print(f"  👉 Recommended action: {actions[alert_id]}")
        
        # For critical alerts, suggest incident recording
        if severity == "critical":
            print(f"  🚨 Consider recording incident: python -m monitoring.reliability_cli record-incident")
    
    def get_weekly_report(self) -> Dict:
        """Generate weekly reliability report."""
        week_ago = datetime.now() - timedelta(days=7)
        
        recent_alerts = [
            a for a in self.alert_history 
            if datetime.fromisoformat(a['timestamp']) > week_ago
        ]
        
        critical_count = sum(1 for a in recent_alerts if a['severity'] == 'critical')
        warning_count = sum(1 for a in recent_alerts if a['severity'] == 'warning')
        
        return {
            "week": week_ago.strftime("%Y-%m-%d") + " to " + datetime.now().strftime("%Y-%m-%d"),
            "total_alerts": len(recent_alerts),
            "critical": critical_count,
            "warning": warning_count,
            "unique_alert_types": len(set(a['id'] for a in recent_alerts)),
            "top_alerts": self._get_top_alerts(recent_alerts, 5)
        }
    
    def _get_top_alerts(self, alerts: List[Dict], n: int) -> List[Dict]:
        """Get top N most frequent alerts."""
        from collections import Counter
        
        alert_counts = Counter(a['id'] for a in alerts)
        top = alert_counts.most_common(n)
        
        return [
            {
                "alert_id": alert_id,
                "count": count,
                "severity": next(a['severity'] for a in alerts if a['id'] == alert_id)
            }
            for alert_id, count in top
        ]


async def main():
    """Run production monitor."""
    monitor = ProductionMonitor(check_interval_seconds=60)
    
    try:
        await monitor.start_monitoring()
    except KeyboardInterrupt:
        monitor.stop_monitoring()
        
        # Print weekly report
        report = monitor.get_weekly_report()
        print(f"\n📊 Weekly Report ({report['week']}):")
        print(f"  Total alerts: {report['total_alerts']}")
        print(f"  Critical: {report['critical']}, Warning: {report['warning']}")
        if report['top_alerts']:
            print(f"  Top alerts:")
            for alert in report['top_alerts']:
                print(f"    - {alert['alert_id']}: {alert['count']} times ({alert['severity']})")


if __name__ == "__main__":
    asyncio.run(main())

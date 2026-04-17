#!/usr/bin/env python3
"""Toil tracking and reduction dashboard.

Tracks manual operational work and prioritizes automation.
Part of SRE practice - reduce toil through automation.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List
from dataclasses import dataclass, asdict
from collections import defaultdict


@dataclass
class ToilTask:
    """Record of manual operational work."""

    id: str
    category: str  # 'alert_response', 'deployment', 'investigation', 'tuning', 'other'
    description: str
    duration_minutes: float
    frequency_per_week: float
    automatable: bool  # Can this be automated?
    automation_effort_hours: float  # Effort to automate
    created_at: str
    last_performed: str


class ToilTracker:
    """Track and analyze operational toil."""

    # Categories of toil
    CATEGORIES = [
        "alert_response",
        "deployment_manual_steps",
        "threshold_tuning",
        "incident_investigation",
        "test_maintenance",
        "reporting",
        "other",
    ]

    def __init__(self, data_dir: str = "./monitoring_data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
        self.toil_file = self.data_dir / "toil_tracking.json"

        self.tasks: List[ToilTask] = []
        self._load_data()

    def _load_data(self):
        """Load toil tracking data."""
        if self.toil_file.exists():
            with open(self.toil_file) as f:
                data = json.load(f)
                self.tasks = [ToilTask(**t) for t in data]

    def _save_data(self):
        """Save toil tracking data."""
        with open(self.toil_file, "w") as f:
            json.dump([asdict(t) for t in self.tasks], f, indent=2)

    def record_toil(
        self,
        category: str,
        description: str,
        duration_minutes: float,
        frequency_per_week: float = 1.0,
        automatable: bool = False,
        automation_effort_hours: float = 0.0,
    ) -> ToilTask:
        """Record a toil task."""
        task_id = f"toil_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"

        task = ToilTask(
            id=task_id,
            category=category,
            description=description,
            duration_minutes=duration_minutes,
            frequency_per_week=frequency_per_week,
            automatable=automatable,
            automation_effort_hours=automation_effort_hours,
            created_at=datetime.utcnow().isoformat(),
            last_performed=datetime.utcnow().isoformat(),
        )

        self.tasks.append(task)
        self._save_data()

        return task

    def calculate_weekly_toil_hours(self) -> Dict:
        """Calculate weekly toil hours by category."""
        hours_by_category = defaultdict(float)

        for task in self.tasks:
            weekly_minutes = task.duration_minutes * task.frequency_per_week
            hours_by_category[task.category] += weekly_minutes / 60

        return dict(hours_by_category)

    def get_automation_opportunities(self) -> List[Dict]:
        """Identify high-value automation opportunities."""
        opportunities = []

        for task in self.tasks:
            if task.automatable and task.automation_effort_hours > 0:
                # Calculate ROI: hours saved / hours to automate
                weekly_hours_saved = (
                    task.duration_minutes * task.frequency_per_week
                ) / 60
                yearly_hours_saved = weekly_hours_saved * 52

                roi = yearly_hours_saved / task.automation_effort_hours

                opportunities.append(
                    {
                        "task_id": task.id,
                        "description": task.description,
                        "category": task.category,
                        "weekly_hours": weekly_hours_saved,
                        "yearly_hours_saved": yearly_hours_saved,
                        "automation_effort": task.automation_effort_hours,
                        "roi": roi,
                        "priority": "high"
                        if roi > 10
                        else "medium"
                        if roi > 5
                        else "low",
                    }
                )

        # Sort by ROI (descending)
        return sorted(opportunities, key=lambda x: x["roi"], reverse=True)

    def get_toil_reduction_progress(self) -> Dict:
        """Track toil reduction over time."""
        # Group by month
        monthly_toil = defaultdict(float)

        for task in self.tasks:
            month = task.created_at[:7]  # YYYY-MM
            monthly_toil[month] += (
                task.duration_minutes * task.frequency_per_week
            ) / 60

        # Calculate trend
        months = sorted(monthly_toil.keys())
        if len(months) >= 2:
            first_month = monthly_toil[months[0]]
            last_month = monthly_toil[months[-1]]
            trend = (
                "decreasing"
                if last_month < first_month
                else "increasing"
                if last_month > first_month
                else "stable"
            )
        else:
            trend = "insufficient_data"

        return {
            "total_months": len(months),
            "monthly_hours": dict(monthly_toil),
            "trend": trend,
            "current_weekly_hours": sum(
                (t.duration_minutes * t.frequency_per_week) / 60 for t in self.tasks
            ),
        }

    def print_dashboard(self):
        """Print toil tracking dashboard."""
        print("\n" + "=" * 60)
        print("🔧 TOIL TRACKING DASHBOARD")
        print("=" * 60)

        # Weekly hours by category
        weekly_hours = self.calculate_weekly_toil_hours()
        total_weekly = sum(weekly_hours.values())

        print(f"\n📊 Weekly Toil Hours: {total_weekly:.1f}")
        print("\nBy Category:")
        for category, hours in sorted(weekly_hours.items(), key=lambda x: -x[1]):
            percentage = (hours / total_weekly * 100) if total_weekly > 0 else 0
            print(f"  {category:30s} {hours:5.1f}h ({percentage:4.1f}%)")

        # Automation opportunities
        opportunities = self.get_automation_opportunities()
        if opportunities:
            print("\n🤖 Top Automation Opportunities (by ROI):")
            for opp in opportunities[:5]:
                emoji = (
                    "🔥"
                    if opp["priority"] == "high"
                    else "⚡"
                    if opp["priority"] == "medium"
                    else "💡"
                )
                print(f"  {emoji} {opp['description'][:40]}")
                print(
                    f"     Yearly savings: {opp['yearly_hours_saved']:.1f}h, ROI: {opp['roi']:.1f}x"
                )

        # Progress
        progress = self.get_toil_reduction_progress()
        print("\n📈 Toil Reduction Progress:")
        print(f"  Trend: {progress['trend'].upper()}")
        print(f"  Current weekly: {progress['current_weekly_hours']:.1f} hours")

        # Target: < 20% of engineering time is toil
        target = 8  # 20% of 40-hour week
        status = "✅" if total_weekly < target else "⚠️"
        print(f"\n{status} Toil Target: {total_weekly:.1f}h / {target}h per week")

        print("=" * 60)

    def generate_automation_backlog(self) -> List[Dict]:
        """Generate prioritized automation backlog."""
        opportunities = self.get_automation_opportunities()

        backlog = []
        for opp in opportunities:
            if opp["priority"] in ["high", "medium"]:
                backlog.append(
                    {
                        "task": opp["description"],
                        "category": opp["category"],
                        "effort_hours": opp["automation_effort"],
                        "impact_hours_per_year": opp["yearly_hours_saved"],
                        "priority": opp["priority"],
                        "roi": opp["roi"],
                    }
                )

        return backlog


def main():
    """CLI for toil tracking."""
    import argparse

    parser = argparse.ArgumentParser(description="Toil Tracker")
    parser.add_argument("--record", action="store_true", help="Record toil task")
    parser.add_argument(
        "--category", choices=ToilTracker.CATEGORIES, help="Toil category"
    )
    parser.add_argument("--description", help="Task description")
    parser.add_argument("--duration", type=float, help="Duration in minutes")
    parser.add_argument("--frequency", type=float, default=1.0, help="Times per week")
    parser.add_argument("--automatable", action="store_true", help="Can be automated")
    parser.add_argument(
        "--automation-effort", type=float, default=0, help="Hours to automate"
    )
    parser.add_argument("--dashboard", action="store_true", help="Show dashboard")
    parser.add_argument(
        "--backlog", action="store_true", help="Show automation backlog"
    )

    args = parser.parse_args()

    tracker = ToilTracker()

    if args.record:
        if not all([args.category, args.description, args.duration]):
            print("❌ --category, --description, --duration required")
            return

        task = tracker.record_toil(
            category=args.category,
            description=args.description,
            duration_minutes=args.duration,
            frequency_per_week=args.frequency,
            automatable=args.automatable,
            automation_effort_hours=args.automation_effort,
        )
        print(f"✅ Toil recorded: {task.id}")

    if args.dashboard:
        tracker.print_dashboard()

    if args.backlog:
        backlog = tracker.generate_automation_backlog()
        print("\n🤖 AUTOMATION BACKLOG (Prioritized by ROI):")
        for item in backlog[:10]:
            print(f"\n  [{item['priority'].upper()}] {item['task']}")
            print(
                f"    Effort: {item['effort_hours']}h | Impact: {item['impact_hours_per_year']:.1f}h/year | ROI: {item['roi']:.1f}x"
            )

    if not any([args.record, args.dashboard, args.backlog]):
        tracker.print_dashboard()


if __name__ == "__main__":
    main()

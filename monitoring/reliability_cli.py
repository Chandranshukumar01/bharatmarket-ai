#!/usr/bin/env python3
"""CLI for Autonomous Reliability System.

Usage:
    python -m monitoring.reliability_cli record-incident \
        --severity P2 \
        --component circuit_breaker \
        --root-cause "threshold too sensitive" \
        --symptoms "unnecessary circuit opens" \
        --test-caught false
    
    python -m monitoring.reliability_cli report
    python -m monitoring.reliability_cli priorities
"""

import argparse
import json
from datetime import datetime
from .autonomous_reliability import reliability_system


def cmd_record_incident(args):
    """Record a new production incident."""
    incident = reliability_system.record_incident(
        severity=args.severity,
        component=args.component,
        root_cause=args.root_cause,
        symptoms=args.symptoms,
        test_caught=args.test_caught
    )
    
    print(f"\n✅ Incident recorded: {incident.incident_id}")
    print(f"   Component: {incident.component}")
    print(f"   Severity: {incident.severity}")
    
    if not incident.test_caught:
        print(f"\n⚠️  ALERT: Uncaught incident - regression test recommended")
        
        # Generate template
        template = reliability_system.generate_regression_test_template(incident)
        print(f"\n📋 Test template generated:")
        print("-" * 60)
        print(template)
        print("-" * 60)


def cmd_report(args):
    """Generate reliability report."""
    report = reliability_system.get_reliability_report()
    
    print("\n" + "=" * 60)
    print("📊 RELIABILITY REPORT")
    print("=" * 60)
    
    print(f"\n📈 Summary:")
    print(f"   Total Incidents: {report['summary']['total_incidents']}")
    print(f"   Caught by Tests: {report['summary']['caught_by_tests']}")
    print(f"   Catch Rate: {report['summary']['catch_rate']:.1%}")
    print(f"   Test Suite Size: {report['summary']['test_suite_size']}")
    
    print(f"\n📁 By Component:")
    for comp, stats in report['by_component'].items():
        catch_rate = stats['caught'] / stats['total'] if stats['total'] > 0 else 0
        print(f"   {comp}: {stats['caught']}/{stats['total']} caught ({catch_rate:.1%})")
    
    print(f"\n🏆 Top 5 Most Valuable Tests:")
    for i, test in enumerate(report['top_valuable_tests'][:5], 1):
        print(f"   {i}. {test['test']}")
        print(f"      Score: {test['priority_score']:.1f} | "
              f"Caught: {test['caught_incidents']} | "
              f"Stability: {test['stability']:.0%}")
        print(f"      Action: {test['action']}")
    
    uncaught = report['uncaught_incidents']
    if uncaught:
        print(f"\n🔴 Uncaught Incidents ({len(uncaught)}):")
        for incident in uncaught[:5]:
            print(f"   - {incident.incident_id}: {incident.root_cause}")
    
    print("\n" + "=" * 60)


def cmd_priorities(args):
    """Show test priorities."""
    priorities = reliability_system.get_test_priorities()
    
    print("\n" + "=" * 60)
    print("🎯 TEST PRIORITIES (Data-Driven)")
    print("=" * 60)
    
    for i, test in enumerate(priorities[:15], 1):
        print(f"\n{i}. {test['test']}")
        print(f"   Priority Score: {test['priority_score']:.1f}")
        print(f"   Incidents Caught: {test['caught_incidents']}")
        print(f"   Stability: {test['stability']:.1%}")
        print(f"   Avg Duration: {test['avg_duration_ms']:.1f}ms")
        print(f"   👉 {test['action']}")
    
    print("\n" + "=" * 60)


def cmd_generate_template(args):
    """Generate test template for incident."""
    # Find incident
    incident = None
    for inc in reliability_system.incidents:
        if inc.incident_id == args.incident_id:
            incident = inc
            break
    
    if not incident:
        print(f"❌ Incident {args.incident_id} not found")
        return
    
    template = reliability_system.generate_regression_test_template(incident)
    print(template)


def main():
    parser = argparse.ArgumentParser(
        description="Autonomous Reliability System CLI"
    )
    subparsers = parser.add_subparsers(dest="command", help="Commands")
    
    # Record incident
    record_parser = subparsers.add_parser("record-incident", help="Record production incident")
    record_parser.add_argument("--severity", required=True, choices=["P0", "P1", "P2", "P3"])
    record_parser.add_argument("--component", required=True)
    record_parser.add_argument("--root-cause", required=True)
    record_parser.add_argument("--symptoms", required=True)
    record_parser.add_argument("--test-caught", type=bool, default=False)
    
    # Report
    subparsers.add_parser("report", help="Generate reliability report")
    
    # Priorities
    subparsers.add_parser("priorities", help="Show test priorities")
    
    # Generate template
    template_parser = subparsers.add_parser("generate-template", help="Generate test template")
    template_parser.add_argument("--incident-id", required=True)
    
    args = parser.parse_args()
    
    if args.command == "record-incident":
        cmd_record_incident(args)
    elif args.command == "report":
        cmd_report(args)
    elif args.command == "priorities":
        cmd_priorities(args)
    elif args.command == "generate-template":
        cmd_generate_template(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()

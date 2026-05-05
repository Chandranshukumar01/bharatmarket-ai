#!/usr/bin/env python3
"""
BharatMarket AI - Incident Commander (Executable Incident System)

This script enforces the 2-Layer Incident Mode System interactively.
It acts as a state machine for human operators during production incidents,
removing the cognitive load of reading documentation under stress.
"""

import sys
import time


def clear_screen():
    print("\033[2J\033[H", end="")


def print_header(text, color="\033[96m"):
    print(f"{color}{'=' * 60}")
    print(f" {text}")
    print(f"{'=' * 60}\033[0m\n")


def print_warning(text):
    print(f"\033[91m[WARNING] {text}\033[0m\n")


def prompt_choice(question, options):
    while True:
        print(f"\033[93m{question}\033[0m")
        for idx, opt in enumerate(options, 1):
            print(f"  {idx}. {opt}")
        choice = input(f"\nSelect option (1-{len(options)}): ").strip()

        if choice.isdigit() and 1 <= int(choice) <= len(options):
            return int(choice)
        print("\033[91mInvalid selection. Try again.\033[0m\n")


def wait_for_enter(prompt="Press ENTER to continue..."):
    input(f"\n\033[90m{prompt}\033[0m")


def mode_1_mitigation():
    clear_screen()
    print_header("🚨 MODE 1: MITIGATION PATH (SERVICE DOWN)", "\033[91m")
    print("STATUS: Users are actively impacted. Goal is to STOP THE BLEEDING.")
    print_warning("DO NOT ATTEMPT TO FIND THE ROOT CAUSE. MITIGATE ONLY.")

    choice = prompt_choice(
        "What is the primary failing component?",
        [
            "API Down / 503 Errors (Complete Outage)",
            "Database Connection Failures / OOM",
            "High Latency / Redis Failures",
            "I don't know / Other",
        ],
    )

    clear_screen()
    if choice == 1:
        print_header("🔴 MITIGATION: API DOWN / 503s", "\033[91m")
        print("ACTION STEPS:")
        print(" 1. Check for recent deployments. If recent -> ROLLBACK IMMEDIATELY.")
        print("    Command: kubectl rollout undo deployment/bharatmarket-ai-api")
        print(" 2. If traffic spike -> Scale replicas or enforce rate limits.")
        print("    Command: kubectl scale deployment bharatmarket-ai-api --replicas=5")
    elif choice == 2:
        print_header("🟡 MITIGATION: DATABASE FAILURE", "\033[93m")
        print("ACTION STEPS:")
        print(" 1. Check DB pods: kubectl get pods -l app=postgres")
        print(" 2. Restart PgBouncer/Postgres if connection pool is exhausted.")
        print(" 3. If unrecoverable -> Enable Maintenance Mode.")
    elif choice == 3:
        print_header("🟠 MITIGATION: HIGH LATENCY / CACHE", "\033[93m")
        print("ACTION STEPS:")
        print(" 1. System should auto-degrade via circuit breakers.")
        print(" 2. If circuit breakers failed, manually disable cache-dependent features.")
        print(" 3. Scale API replicas to absorb load.")
    else:
        print_header("⚪ MITIGATION: ESCALATION", "\033[91m")
        print("ACTION STEPS:")
        print(" 1. Page the Engineering Lead IMMEDIATELY.")
        print(" 2. Declare SEV-1 in #incidents slack channel.")

    wait_for_enter("Press ENTER once mitigation actions have been executed...")
    confirm_recovery()


def mode_2_triage():
    clear_screen()
    print_header("⚠️ MODE 2: TRIAGE PATH (DEGRADED/SLOW)", "\033[93m")
    print("STATUS: System is degraded but impact is unclear.")

    print("ACTION STEPS:")
    print(" 1. View #production-alerts channel or Grafana Dashboards.")
    print(" 2. Verify Externally: Load the production URL yourself.")
    print(" 3. Determine Scope: All users, specific feature, or internal tools?")

    wait_for_enter("Press ENTER once you have verified the impact...")

    choice = prompt_choice(
        "Is the system actually impacting users/customers?",
        [
            "YES - Users are seeing errors or severe latency.",
            "NO - It's an internal issue or false alarm.",
        ],
    )

    if choice == 1:
        print("\n\033[91mESCALATING TO MODE 1 (MITIGATION)...\033[0m")
        time.sleep(1.5)
        mode_1_mitigation()
    else:
        clear_screen()
        print_header("✅ FALSE ALARM / INTERNAL ISSUE", "\033[92m")
        print("ACTION STEPS:")
        print(" 1. Acknowledge the alert.")
        print(" 2. Debug asynchronously via docs/TROUBLESHOOTING.md.")
        print("\nExiting Incident Commander.")
        sys.exit(0)


def mode_3_unknown():
    clear_screen()
    print_header("📡 MODE 3: UNKNOWN ALERT", "\033[94m")
    print("STATUS: Pager/Alert fired, but system status is unknown.")

    print("ACTION STEPS:")
    print(" 1. Open docs/runbooks/observability-alerts.md to map the signal.")
    print(" 2. Identify the alert severity (Critical vs Warning).")

    wait_for_enter("Press ENTER once you have mapped the alert...")

    choice = prompt_choice(
        "What is the outcome of the alert mapping?",
        [
            "It maps to a CRITICAL issue / Service Down",
            "It maps to a WARNING / Degraded Performance",
            "It is a known False Positive",
        ],
    )

    if choice == 1:
        print("\n\033[91mROUTING TO MODE 1 (MITIGATION)...\033[0m")
        time.sleep(1.5)
        mode_1_mitigation()
    elif choice == 2:
        print("\n\033[93mROUTING TO MODE 2 (TRIAGE)...\033[0m")
        time.sleep(1.5)
        mode_2_triage()
    else:
        print("\n\033[92mAlert acknowledged. Exiting.\033[0m")
        sys.exit(0)


def confirm_recovery():
    clear_screen()
    print_header("🔄 CONFIRM RECOVERY", "\033[96m")

    choice = prompt_choice(
        "Did the mitigation actions stabilize the system?",
        [
            "YES - Error rates dropping, latency returning to baseline.",
            "NO - System is still failing.",
        ],
    )

    if choice == 1:
        clear_screen()
        print_header("🎉 RESOLVE & DELEGATE", "\033[92m")
        print("ACTION STEPS:")
        print(" 1. Communicate Resolution in Slack:")
        print("    'RESOLVED: Impact mitigated. System stable.'")
        print(" 2. You may now proceed to Root Cause Analysis.")
        print("    Open docs/TROUBLESHOOTING.md")
        print(" 3. Schedule Post-Mortem within 48 hours.")
        print("\nIncident Commander Session Complete.")
        sys.exit(0)
    else:
        print("\n\033[91mMITIGATION FAILED. ESCALATING.\033[0m")
        print(" 1. Page Engineering Lead immediately.")
        print(" 2. Escalate to #incidents channel.")
        sys.exit(1)


def main():
    clear_screen()
    print_header("BharatMarket AI - INCIDENT COMMANDER", "\033[95m")
    print("WARNING: You are initiating a production incident response session.\n")

    choice = prompt_choice(
        "What is the current state of the system?",
        [
            "[MODE 1] SERVICE DOWN (Users actively impacted)",
            "[MODE 2] DEGRADED/SLOW (Unclear impact, partial failure)",
            "[MODE 3] UNKNOWN ALERT (Pager fired, status unknown)",
            "Exit",
        ],
    )

    if choice == 1:
        mode_1_mitigation()
    elif choice == 2:
        mode_2_triage()
    elif choice == 3:
        mode_3_unknown()
    else:
        sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n\033[91mIncident Commander aborted by user.\033[0m")
        sys.exit(1)

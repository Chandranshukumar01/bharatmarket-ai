#!/usr/bin/env python3
"""
AI Memory Kernel - Adversarial Reviewer Layer

Non-executing risk analyzer that monitors decision quality over time.
Generates risk scores (0-1) and flags anomalies for POLICY tuning.
Does NOT block execution - only produces intelligence for governance.
"""

import json
import math
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, List, Tuple
from collections import defaultdict

KERNEL_DIR = Path("memory/KERNEL")
PROOF_FILE = KERNEL_DIR / "PROOF.log"
STATE_FILE = KERNEL_DIR / "STATE.json"
POLICY_FILE = KERNEL_DIR / "POLICY.json"
RISK_REPORT = KERNEL_DIR / "RISK_REPORT.json"

# ═══════════════════════════════════════════════════════════════════════════════
# REVIEWER: Risk Analysis (Non-Blocking)
# ═══════════════════════════════════════════════════════════════════════════════

class AdversarialReviewer:
    """
    Reviews decisions without blocking execution.
    Generates risk scores and flags for POLICY tuning.
    """
    
    def analyze(self) -> Dict:
        """Full adversarial review of current state + history."""
        report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "state_hash": self._get_current_hash(),
            "risk_scores": {},
            "anomalies": [],
            "policy_suggestions": [],
            "drift_metrics": {}
        }
        
        # Risk 1: Deletion density over time
        density_risk = self._analyze_deletion_density()
        report["risk_scores"]["deletion_density"] = density_risk
        if density_risk > 0.7:
            report["anomalies"].append(f"High deletion density: {density_risk:.2f}")
            report["policy_suggestions"].append("Consider lowering max_deletions_per_batch")
        
        # Risk 2: Module survival rate
        survival_risk = self._analyze_module_survival()
        report["risk_scores"]["module_survival"] = survival_risk
        if survival_risk > 0.8:
            report["anomalies"].append(f"Low module survival: {survival_risk:.2f}")
            report["policy_suggestions"].append("Review protected_modules list")
        
        # Risk 3: Repeated candidate patterns
        repetition_risk = self._analyze_repetition_patterns()
        report["risk_scores"]["repetition"] = repetition_risk
        if repetition_risk > 0.6:
            report["anomalies"].append(f"High repetition: {repetition_risk:.2f}")
            report["policy_suggestions"].append("Decision logic may be stuck - review classify rules")
        
        # Risk 4: False-positive reversals
        reversal_risk = self._analyze_reversals()
        report["risk_scores"]["reversals"] = reversal_risk
        if reversal_risk > 0.5:
            report["anomalies"].append(f"High reversal rate: {reversal_risk:.2f}")
            report["policy_suggestions"].append("Classification confidence too low - tighten criteria")
        
        # Overall risk score (weighted average)
        weights = {"deletion_density": 0.3, "module_survival": 0.3, "repetition": 0.2, "reversals": 0.2}
        overall = sum(report["risk_scores"][k] * weights[k] for k in weights)
        report["overall_risk"] = overall
        
        # Drift metrics over time
        report["drift_metrics"] = self._compute_drift_metrics()
        
        return report
    
    def _get_current_hash(self) -> str:
        """Get current state hash."""
        if STATE_FILE.exists():
            return json.loads(STATE_FILE.read_text()).get("hash", "unknown")
        return "unknown"
    
    def _analyze_deletion_density(self) -> float:
        """
        Risk: Too many deletions in short time window.
        Returns 0-1 risk score.
        """
        if not PROOF_FILE.exists():
            return 0.0
        
        entries = []
        for line in PROOF_FILE.read_text().strip().split("\n"):
            if line:
                try:
                    entries.append(json.loads(line))
                except:
                    continue
        
        if len(entries) < 2:
            return 0.0
        
        # Calculate deletions per day
        from datetime import datetime
        timestamps = []
        deletion_counts = []
        
        for entry in entries:
            ts = entry.get("timestamp", "")
            if ts:
                try:
                    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                    timestamps.append(dt)
                    deletion_counts.append(entry.get("deleted_count", 0))
                except:
                    continue
        
        if len(timestamps) < 2:
            return 0.0
        
        # Sort by time
        sorted_data = sorted(zip(timestamps, deletion_counts))
        timestamps, deletion_counts = zip(*sorted_data)
        
        # Calculate time span in days
        time_span_days = (timestamps[-1] - timestamps[0]).total_seconds() / 86400
        if time_span_days == 0:
            return 0.5  # Multiple executions same day = moderate risk
        
        total_deletions = sum(deletion_counts)
        deletions_per_day = total_deletions / time_span_days
        
        # Risk scales with deletion rate (0-100 deletions/day maps to 0-1)
        risk = min(deletions_per_day / 100.0, 1.0)
        return risk
    
    def _analyze_module_survival(self) -> float:
        """
        Risk: Some modules being deleted too aggressively.
        Returns 0-1 (0 = all survive, 1 = high deletion rate).
        """
        if not PROOF_FILE.exists():
            return 0.0
        
        # Get deleted files by module
        module_deletions = defaultdict(int)
        
        for line in PROOF_FILE.read_text().strip().split("\n"):
            if line:
                try:
                    entry = json.loads(line)
                    for f in entry.get("files", []):
                        # Extract module from path
                        parts = f.replace("\\", "/").split("/")
                        if len(parts) >= 2:
                            module = parts[1] if parts[0] == "tests" else parts[0]
                            module_deletions[module] += 1
                except:
                    continue
        
        if not module_deletions:
            return 0.0
        
        # Risk = max deletions in any single module / total deletions
        max_in_module = max(module_deletions.values())
        total = sum(module_deletions.values())
        
        if total == 0:
            return 0.0
        
        concentration = max_in_module / total
        return concentration
    
    def _analyze_repetition_patterns(self) -> float:
        """
        Risk: Same files being candidates repeatedly.
        Returns 0-1 (1 = same files keep appearing).
        """
        if not PROOF_FILE.exists():
            return 0.0
        
        all_deleted = []
        for line in PROOF_FILE.read_text().strip().split("\n"):
            if line:
                try:
                    entry = json.loads(line)
                    all_deleted.extend(entry.get("files", []))
                except:
                    continue
        
        if len(all_deleted) < 5:
            return 0.0
        
        # Count unique vs total
        unique = len(set(all_deleted))
        total = len(all_deleted)
        
        # Risk = 1 - (unique / total)
        # If all unique: risk = 0
        # If many repeats: risk approaches 1
        repetition_rate = 1.0 - (unique / total)
        return repetition_rate
    
    def _analyze_reversals(self) -> float:
        """
        Risk: Files deleted then restored (false positives).
        Simplified: checks for low confidence deletions.
        """
        if not PROOF_FILE.exists():
            return 0.0
        
        # Check if any deletions had warnings or low confidence
        # In real system, would track git history for restores
        # Here we proxy by checking if execution was manual vs automated
        
        entries = []
        for line in PROOF_FILE.read_text().strip().split("\n"):
            if line:
                try:
                    entries.append(json.loads(line))
                except:
                    continue
        
        # Manual batches are higher risk (human override)
        manual_count = sum(1 for e in entries if "MANUAL" in e.get("action", ""))
        total = len(entries)
        
        if total == 0:
            return 0.0
        
        # Higher ratio of manual = higher reversal risk
        return manual_count / total
    
    def _compute_drift_metrics(self) -> Dict:
        """Compute drift in decision patterns over time."""
        return {
            "executions_count": self._get_execution_count(),
            "avg_deletions_per_execution": self._get_avg_deletions(),
            "time_since_last_execution_hours": self._get_time_since_last(),
            "policy_version_stability": self._check_policy_stability()
        }
    
    def _get_execution_count(self) -> int:
        """Count total executions."""
        if not PROOF_FILE.exists():
            return 0
        return len([l for l in PROOF_FILE.read_text().strip().split("\n") if l])
    
    def _get_avg_deletions(self) -> float:
        """Average deletions per execution."""
        if not PROOF_FILE.exists():
            return 0.0
        
        counts = []
        for line in PROOF_FILE.read_text().strip().split("\n"):
            if line:
                try:
                    entry = json.loads(line)
                    counts.append(entry.get("deleted_count", 0))
                except:
                    continue
        
        return sum(counts) / len(counts) if counts else 0.0
    
    def _get_time_since_last(self) -> float:
        """Hours since last execution."""
        if not PROOF_FILE.exists():
            return float('inf')
        
        from datetime import datetime
        
        last_ts = None
        for line in PROOF_FILE.read_text().strip().split("\n"):
            if line:
                try:
                    entry = json.loads(line)
                    ts = entry.get("timestamp", "")
                    if ts:
                        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                        if last_ts is None or dt > last_ts:
                            last_ts = dt
                except:
                    continue
        
        if last_ts is None:
            return float('inf')
        
        now = datetime.now(timezone.utc)
        hours = (now - last_ts).total_seconds() / 3600
        return round(hours, 1)
    
    def _check_policy_stability(self) -> str:
        """Check if POLICY version has been stable."""
        if not POLICY_FILE.exists():
            return "unknown"
        
        policy = json.loads(POLICY_FILE.read_text())
        return f"v{policy.get('version', 'unknown')}"

# ═══════════════════════════════════════════════════════════════════════════════
# CLI
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="AI Kernel Adversarial Reviewer")
    parser.add_argument("--output", "-o", help="Output file for report")
    parser.add_argument("--threshold", "-t", type=float, default=0.7, help="Risk threshold for alerts")
    
    args = parser.parse_args()
    
    print("[REVIEW] Adversarial Review Starting...")
    print(f"[REVIEW] Threshold: {args.threshold}")
    print()
    
    reviewer = AdversarialReviewer()
    report = reviewer.analyze()
    
    # Display results
    print("=" * 60)
    print("RISK ANALYSIS REPORT")
    print("=" * 60)
    
    print(f"\nState Hash: {report['state_hash'][:16]}...")
    print(f"Overall Risk: {report['overall_risk']:.2f}")
    
    print("\n[SCORES]")
    for metric, score in report['risk_scores'].items():
        status = "[WARN]" if score > args.threshold else "[OK]"
        print(f"   {status} {metric}: {score:.2f}")
    
    if report['anomalies']:
        print("\n[ANOMALIES]")
        for a in report['anomalies']:
            print(f"   [WARN] {a}")
    
    if report['policy_suggestions']:
        print("\n[SUGGESTIONS]")
        for s in report['policy_suggestions']:
            print(f"   -> {s}")
    
    print("\n[DRIFT METRICS]")
    for metric, value in report['drift_metrics'].items():
        print(f"   {metric}: {value}")
    
    # Save report
    output_file = Path(args.output) if args.output else RISK_REPORT
    output_file.write_text(json.dumps(report, indent=2))
    print(f"\n[OK] Report saved: {output_file}")
    
    # Exit code based on risk
    if report['overall_risk'] > args.threshold:
        print(f"\n[WARN] Overall risk {report['overall_risk']:.2f} exceeds threshold {args.threshold}")
        print("       Review recommended but NOT blocking execution")
        return 1  # Non-zero exit for CI awareness, but not blocking
    else:
        print(f"\n[OK] Risk within acceptable range")
        return 0

if __name__ == '__main__':
    exit(main())

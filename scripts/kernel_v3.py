#!/usr/bin/env python3
"""
AI Memory Kernel v3 — Autonomous Decision Engine with Confidence Thresholds

Fresh Source of Truth Principle:
- Every decision uses CURRENT state snapshot
- No assumptions, no cached classifications
- 90%+ confidence threshold for autonomous execution
- Periodic verification layer for self-correction

Architecture:
  STATE → DECIDE(confidence≥0.90) → EXECUTE → VERIFY → LEARN → UPDATE POLICY
"""

import json
import hashlib
import subprocess
import sys
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict

KERNEL_DIR = Path("memory/KERNEL")
STATE_FILE = KERNEL_DIR / "STATE.json"
POLICY_FILE = KERNEL_DIR / "POLICY.json"
PROOF_FILE = KERNEL_DIR / "PROOF.log"
VERIFICATION_FILE = KERNEL_DIR / "VERIFICATION_LOG.json"
CONFIDENCE_THRESHOLD = 0.90

# ═══════════════════════════════════════════════════════════════════════════════
# FRESH TRUTH: Always reload state, never use cached data
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class Decision:
    """Single decision with confidence score."""
    file: str
    action: str  # "DELETE" | "KEEP" | "REVIEW"
    confidence: float  # 0.0 - 1.0
    reason: str
    evidence: Dict  # Fresh data supporting decision
    
    def is_autonomous_safe(self) -> bool:
        """Check if decision meets 90%+ confidence for autonomous execution."""
        return self.action == "DELETE" and self.confidence >= CONFIDENCE_THRESHOLD

class FreshStateLoader:
    """Always reloads fresh state — no caching."""
    
    @staticmethod
    def load() -> Dict:
        """Load current STATE — fresh every time."""
        if not STATE_FILE.exists():
            raise ValueError("No STATE found. Run 'snapshot' first.")
        return json.loads(STATE_FILE.read_text())
    
    @staticmethod
    def load_policy() -> Dict:
        """Load current POLICY — fresh every time."""
        if not POLICY_FILE.exists():
            raise ValueError("No POLICY found. Run 'init' first.")
        return json.loads(POLICY_FILE.read_text())

# ═══════════════════════════════════════════════════════════════════════════════
# DECISION ENGINE: Confidence-based classification
# ═══════════════════════════════════════════════════════════════════════════════

class AutonomousDecisionEngine:
    """
    Makes decisions with calibrated confidence scores.
    Only recommends autonomous execution at 90%+ confidence.
    """
    
    def decide(self, fresh_state: Dict) -> List[Decision]:
        """
        Classify all files with confidence scores based on FRESH evidence.
        No assumptions — only verifiable signals.
        """
        decisions = []
        
        for file_path, file_info in fresh_state.get("files", {}).items():
            decision = self._classify_with_confidence(file_path, file_info)
            decisions.append(decision)
        
        return decisions
    
    def _classify_with_confidence(self, file_path: str, file_info: Dict) -> Decision:
        """
        Classify single file with evidence-based confidence.
        Confidence = f(verifiable_signals), not heuristics.
        """
        evidence = {}
        
        # Signal 1: File size (100% verifiable)
        size = file_info.get("size", 0)
        evidence["size_bytes"] = size
        
        if size == 0:
            # Empty file = 100% confidence safe to delete
            return Decision(
                file=file_path,
                action="DELETE",
                confidence=1.0,
                reason="Empty file (0 bytes) — no content to test",
                evidence=evidence
            )
        
        # Signal 2: Check for @pytest.mark.skip (permanent skips)
        skip_evidence = self._check_skip_markers(file_path)
        evidence["skip_markers"] = skip_evidence
        
        if skip_evidence.get("has_permanent_skip", False):
            # Permanent skip = high confidence (but verify it's not conditional)
            permanent_count = skip_evidence.get("permanent_skip_count", 0)
            if permanent_count >= 2:
                return Decision(
                    file=file_path,
                    action="DELETE",
                    confidence=0.95,
                    reason=f"Multiple permanent @pytest.mark.skip ({permanent_count}) — tests disabled",
                    evidence=evidence
                )
            elif permanent_count == 1:
                return Decision(
                    file=file_path,
                    action="DELETE",
                    confidence=0.85,  # Below 90% threshold
                    reason="Single permanent skip — verify before delete",
                    evidence=evidence
                )
        
        # Signal 3: Mock density (heuristic, lower confidence)
        mock_evidence = self._analyze_mock_density(file_path)
        evidence["mock_analysis"] = mock_evidence
        
        mock_count = mock_evidence.get("mock_count", 0)
        if mock_count >= 15:
            return Decision(
                file=file_path,
                action="REVIEW",
                confidence=0.70,
                reason=f"Extremely mock-heavy ({mock_count} mocks) — needs coverage validation",
                evidence=evidence
            )
        elif mock_count >= 8:
            return Decision(
                file=file_path,
                action="REVIEW",
                confidence=0.60,
                reason=f"Mock-heavy ({mock_count} mocks) — verify coverage contribution",
                evidence=evidence
            )
        
        # Default: KEEP (lowest confidence, no evidence for deletion)
        return Decision(
            file=file_path,
            action="KEEP",
            confidence=0.30,
            reason="No deletion signals — preserving",
            evidence=evidence
        )
    
    def _check_skip_markers(self, file_path: str) -> Dict:
        """Check for @pytest.mark.skip (permanent) vs skipif (conditional)."""
        try:
            content = Path(file_path).read_text(encoding='utf-8', errors='ignore')
            
            # Count permanent skips (not skipif)
            permanent_skips = content.count("@pytest.mark.skip(")
            conditional_skips = content.count("@pytest.mark.skipif(")
            
            return {
                "permanent_skip_count": permanent_skips,
                "conditional_skip_count": conditional_skips,
                "has_permanent_skip": permanent_skips > 0,
                "has_conditional_skip": conditional_skips > 0
            }
        except Exception as e:
            return {"error": str(e), "has_permanent_skip": False}
    
    def _analyze_mock_density(self, file_path: str) -> Dict:
        """Analyze mock usage in file."""
        try:
            content = Path(file_path).read_text(encoding='utf-8', errors='ignore')
            
            mock_patterns = ["@patch", "Mock()", "MagicMock", "mock_", "AsyncMock"]
            mock_count = sum(content.count(p) for p in mock_patterns)
            
            lines = len(content.split('\n'))
            mock_density = mock_count / lines if lines > 0 else 0
            
            return {
                "mock_count": mock_count,
                "line_count": lines,
                "mock_density": mock_density,
                "is_mock_dominant": mock_density > 0.3
            }
        except Exception as e:
            return {"error": str(e), "mock_count": 0}

# ═══════════════════════════════════════════════════════════════════════════════
# VERIFICATION LAYER: Decision replay + correctness tracking
# ═══════════════════════════════════════════════════════════════════════════════

class VerificationLayer:
    """
    Periodic verification of decision correctness.
    Replays past decisions against fresh state to detect drift.
    """
    
    def verify_recent_decisions(self, lookback_count: int = 5) -> Dict:
        """
        Replay recent decisions to verify they were correct.
        Detects: false positives, missed opportunities, drift.
        """
        if not PROOF_FILE.exists():
            return {"status": "no_data", "verifications": []}
        
        # Load proof history
        entries = []
        for line in PROOF_FILE.read_text().strip().split('\n'):
            if line:
                try:
                    entries.append(json.loads(line))
                except:
                    continue
        
        # Verify recent executions
        verifications = []
        for entry in entries[-lookback_count:]:
            verification = self._verify_single_execution(entry)
            verifications.append(verification)
        
        # Compute correctness metrics
        total = len(verifications)
        correct = sum(1 for v in verifications if v.get("was_correct", False))
        false_positives = sum(1 for v in verifications if v.get("false_positive", False))
        
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "lookback_count": lookback_count,
            "correctness_rate": correct / total if total > 0 else 0,
            "false_positive_rate": false_positives / total if total > 0 else 0,
            "verifications": verifications,
            "policy_suggestions": self._generate_suggestions(verifications)
        }
    
    def _verify_single_execution(self, proof_entry: Dict) -> Dict:
        """Verify if a past execution was correct."""
        deleted_files = proof_entry.get("files", [])
        
        # Check if files were actually deleted (should not exist)
        actually_deleted = []
        still_exist = []
        
        for f in deleted_files:
            if Path(f).exists():
                still_exist.append(f)
            else:
                actually_deleted.append(f)
        
        # Check if deleted files should have been kept (false positive)
        # Proxy: if file had coverage contribution (simplified)
        false_positives = self._detect_false_positives(still_exist)
        
        return {
            "execution_time": proof_entry.get("timestamp"),
            "files_count": len(deleted_files),
            "actually_deleted": len(actually_deleted),
            "still_exist": len(still_exist),
            "false_positives": false_positives,
            "was_correct": len(false_positives) == 0 and len(still_exist) == 0,
            "false_positive": len(false_positives) > 0
        }
    
    def _detect_false_positives(self, files_that_still_exist: List[str]) -> List[str]:
        """Detect files that should not have been deleted."""
        # Simplified: files that still exist might indicate git revert
        # In full system, would check coverage contribution
        return files_that_still_exist
    
    def _generate_suggestions(self, verifications: List[Dict]) -> List[str]:
        """Generate POLICY tuning suggestions based on verification."""
        suggestions = []
        
        false_positive_count = sum(1 for v in verifications if v.get("false_positive"))
        if false_positive_count > 0:
            suggestions.append(f"False positives detected: {false_positive_count}. Raise confidence threshold.")
        
        correctness_rate = sum(1 for v in verifications if v.get("was_correct")) / len(verifications) if verifications else 0
        if correctness_rate < 0.95:
            suggestions.append(f"Correctness rate {correctness_rate:.2%} below 95%. Review classification rules.")
        
        return suggestions
    
    def log_verification(self, verification: Dict):
        """Log verification results for drift tracking."""
        if not VERIFICATION_FILE.exists():
            verifications = []
        else:
            verifications = json.loads(VERIFICATION_FILE.read_text())
        
        verifications.append(verification)
        VERIFICATION_FILE.write_text(json.dumps(verifications[-50:], indent=2))  # Keep last 50

# ═══════════════════════════════════════════════════════════════════════════════
# AUTONOMOUS EXECUTOR: 90%+ confidence gate
# ═══════════════════════════════════════════════════════════════════════════════

class AutonomousExecutor:
    """
    Executes decisions autonomously ONLY at 90%+ confidence.
    Lower confidence decisions require external review.
    """
    
    def execute_autonomous_batch(self, decisions: List[Decision], dry_run: bool = True) -> Dict:
        """
        Execute only 90%+ confidence DELETE decisions.
        Returns execution report.
        """
        # Filter to autonomous-safe decisions
        autonomous_deletes = [d for d in decisions if d.is_autonomous_safe()]
        
        # Hard limit: max 20 per batch
        if len(autonomous_deletes) > 20:
            print(f"[WARN] {len(autonomous_deletes)} autonomous deletes exceeds limit — truncating to 20")
            autonomous_deletes = autonomous_deletes[:20]
        
        results = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "dry_run": dry_run,
            "autonomous_count": len(autonomous_deletes),
            "manual_review_count": len([d for d in decisions if d.action == "DELETE" and not d.is_autonomous_safe()]),
            "executed": [],
            "failed": [],
            "skipped": []
        }
        
        print(f"[EXEC] Autonomous batch: {len(autonomous_deletes)} deletions (90%+ confidence)")
        
        if dry_run:
            for d in autonomous_deletes[:5]:
                print(f"   [DRY] Would delete: {Path(d.file).name} (confidence: {d.confidence:.2f})")
            if len(autonomous_deletes) > 5:
                print(f"   ... and {len(autonomous_deletes) - 5} more")
            results["executed"] = [d.file for d in autonomous_deletes]
            return results
        
        # Real execution
        for decision in autonomous_deletes:
            try:
                result = subprocess.run(
                    ["git", "rm", decision.file],
                    capture_output=True,
                    text=True
                )
                if result.returncode == 0:
                    results["executed"].append(decision.file)
                    print(f"   [OK] Deleted: {Path(decision.file).name}")
                else:
                    results["failed"].append({"file": decision.file, "error": result.stderr})
                    print(f"   [FAIL] {Path(decision.file).name}: {result.stderr[:50]}")
            except Exception as e:
                results["failed"].append({"file": decision.file, "error": str(e)})
                print(f"   [FAIL] {Path(decision.file).name}: {e}")
        
        return results

# ═══════════════════════════════════════════════════════════════════════════════
# CLI
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="AI Kernel v3 — Autonomous Decision Engine")
    subparsers = parser.add_subparsers(dest="cmd")
    
    # decide
    subparsers.add_parser("decide", help="Make decisions with confidence scores")
    
    # execute
    exec_parser = subparsers.add_parser("execute", help="Execute 90%+ confidence deletions")
    exec_parser.add_argument("--dry-run", action="store_true", help="Simulate execution")
    
    # verify
    verify_parser = subparsers.add_parser("verify", help="Verify past decisions")
    verify_parser.add_argument("--lookback", type=int, default=5, help="Executions to verify")
    
    # status
    subparsers.add_parser("status", help="Show autonomous decision status")
    
    args = parser.parse_args()
    
    if args.cmd == "decide":
        print("[DECIDE] Loading fresh state...")
        fresh_state = FreshStateLoader.load()
        
        print(f"[DECIDE] Analyzing {len(fresh_state.get('files', {}))} files with confidence scoring...")
        engine = AutonomousDecisionEngine()
        decisions = engine.decide(fresh_state)
        
        # Report
        autonomous = [d for d in decisions if d.is_autonomous_safe()]
        manual_review = [d for d in decisions if d.action == "DELETE" and not d.is_autonomous_safe()]
        keep = [d for d in decisions if d.action == "KEEP"]
        review = [d for d in decisions if d.action == "REVIEW"]
        
        print(f"\n[DECIDE] Results:")
        print(f"   Autonomous (90%+): {len(autonomous)} files")
        print(f"   Manual review (85-90%): {len(manual_review)} files")
        print(f"   Keep: {len(keep)} files")
        print(f"   Review (other): {len(review)} files")
        
        if autonomous:
            print(f"\n   [AUTONOMOUS BATCH — Ready to execute]")
            for d in autonomous[:5]:
                print(f"   [OK] {Path(d.file).name}: {d.confidence:.0%} — {d.reason}")
            if len(autonomous) > 5:
                print(f"   ... and {len(autonomous) - 5} more")
        
        if manual_review:
            print(f"\n   [MANUAL REVIEW REQUIRED — Below 90% threshold]")
            for d in manual_review[:3]:
                print(f"   [REVIEW] {Path(d.file).name}: {d.confidence:.0%} — {d.reason}")
    
    elif args.cmd == "execute":
        fresh_state = FreshStateLoader.load()
        engine = AutonomousDecisionEngine()
        decisions = engine.decide(fresh_state)
        
        executor = AutonomousExecutor()
        results = executor.execute_autonomous_batch(decisions, dry_run=args.dry_run)
        
        if not args.dry_run and results["executed"]:
            # Log to PROOF
            proof_entry = {
                "timestamp": results["timestamp"],
                "action": "AUTONOMOUS_BATCH",
                "state_hash": fresh_state.get("hash", "unknown"),
                "deleted_count": len(results["executed"]),
                "failed_count": len(results["failed"]),
                "files": results["executed"],
                "confidence_threshold": CONFIDENCE_THRESHOLD
            }
            with open(PROOF_FILE, "a") as f:
                f.write(json.dumps(proof_entry) + "\n")
            print(f"\n[OK] Logged to PROOF: {len(results['executed'])} files")
    
    elif args.cmd == "verify":
        print(f"[VERIFY] Replaying last {args.lookback} executions...")
        verifier = VerificationLayer()
        verification = verifier.verify_recent_decisions(args.lookback)
        
        print(f"\n[VERIFY] Results:")
        print(f"   Correctness rate: {verification.get('correctness_rate', 0):.1%}")
        print(f"   False positive rate: {verification.get('false_positive_rate', 0):.1%}")
        
        if verification.get("policy_suggestions"):
            print(f"\n   [SUGGESTIONS]")
            for s in verification["policy_suggestions"]:
                print(f"   -> {s}")
        
        verifier.log_verification(verification)
    
    elif args.cmd == "status":
        fresh_state = FreshStateLoader.load()
        
        print("[STATUS] Kernel v3 — Autonomous Decision Engine")
        print(f"   State: {fresh_state.get('hash', 'unknown')[:16]}...")
        print(f"   Files: {len(fresh_state.get('files', {}))}")
        print(f"   Confidence threshold: {CONFIDENCE_THRESHOLD:.0%}")
        
        # Count PROOF entries
        if PROOF_FILE.exists():
            entries = len([l for l in PROOF_FILE.read_text().strip().split("\n") if l])
            print(f"   Executions: {entries}")
        
        if VERIFICATION_FILE.exists():
            verifications = json.loads(VERIFICATION_FILE.read_text())
            if verifications:
                last = verifications[-1]
                print(f"   Last verification: {last.get('correctness_rate', 0):.1%} correct")
    
    else:
        parser.print_help()

if __name__ == "__main__":
    main()

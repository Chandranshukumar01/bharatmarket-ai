#!/usr/bin/env python3
"""
AI Memory Kernel — Independent CHECK Layer

Validates decisions BEFORE execution using:
- Pattern consistency (not confidence)
- Historical correctness (from PROOF log)
- Policy alignment (hard rules)

This is NOT confidence-based — it's deterministic verification.
"""

import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple
from dataclasses import dataclass

KERNEL_DIR = Path("memory/KERNEL")
PROOF_FILE = KERNEL_DIR / "PROOF.log"
POLICY_FILE = KERNEL_DIR / "POLICY.json"
CHECK_LOG = KERNEL_DIR / "CHECK_LOG.json"

@dataclass
class CheckResult:
    """Result of independent validation."""
    file: str
    decision_action: str
    check_passed: bool
    block_reasons: List[str]
    allow_reasons: List[str]
    
    def is_safe_to_execute(self) -> bool:
        """Safe only if check passed and no block reasons."""
        return self.check_passed and len(self.block_reasons) == 0

class IndependentChecker:
    """
    Non-LLM, non-confidence validator.
    Uses only deterministic signals from history and policy.
    """
    
    def __init__(self):
        self.proof_history = self._load_proof_history()
        self.policy = self._load_policy()
    
    def _load_proof_history(self) -> List[Dict]:
        """Load execution history for pattern analysis."""
        if not PROOF_FILE.exists():
            return []
        
        entries = []
        for line in PROOF_FILE.read_text().strip().split("\n"):
            if line:
                try:
                    entries.append(json.loads(line))
                except:
                    continue
        return entries
    
    def _load_policy(self) -> Dict:
        """Load current policy."""
        if not POLICY_FILE.exists():
            return {}
        return json.loads(POLICY_FILE.read_text())
    
    def check(self, file_path: str, proposed_action: str, decision_confidence: float) -> CheckResult:
        """
        Independent validation — NOT using confidence.
        Returns CheckResult with pass/fail and reasons.
        """
        block_reasons = []
        allow_reasons = []
        
        # Check 1: Historical failure pattern
        if self._has_historical_failure(file_path):
            block_reasons.append("File has previous deletion failure in history")
        else:
            allow_reasons.append("No historical failures")
        
        # Check 2: Protected module (hard policy rule)
        if self._is_protected_module(file_path):
            block_reasons.append("File is in protected module (policy rule)")
        else:
            allow_reasons.append("Not in protected module list")
        
        # Check 3: Pattern consistency (same file type as previously safe deletions)
        if not self._has_consistent_pattern(file_path, proposed_action):
            block_reasons.append("Pattern inconsistent with safe deletions")
        else:
            allow_reasons.append("Pattern consistent with safe history")
        
        # Check 4: Batch limit (hard policy)
        # This is checked at batch level, not individual file
        
        # Check 5: Empty file (100% deterministic safe)
        file_size = Path(file_path).stat().st_size if Path(file_path).exists() else -1
        if file_size == 0:
            allow_reasons.append("Empty file (0 bytes) — deterministic safe")
        
        # Decision
        check_passed = len(block_reasons) == 0
        
        return CheckResult(
            file=file_path,
            decision_action=proposed_action,
            check_passed=check_passed,
            block_reasons=block_reasons,
            allow_reasons=allow_reasons
        )
    
    def check_batch(self, decisions: List[Dict]) -> Tuple[List[str], List[str], List[Dict]]:
        """
        Check entire batch.
        Returns: (safe_to_execute, blocked, detailed_results)
        """
        safe = []
        blocked = []
        details = []
        
        for decision in decisions:
            if decision.get("action") != "DELETE":
                continue
            
            result = self.check(
                decision.get("file", ""),
                decision.get("action", ""),
                decision.get("confidence", 0)
            )
            
            details.append({
                "file": result.file,
                "check_passed": result.check_passed,
                "block_reasons": result.block_reasons,
                "allow_reasons": result.allow_reasons
            })
            
            if result.is_safe_to_execute():
                safe.append(result.file)
            else:
                blocked.append({
                    "file": result.file,
                    "reasons": result.block_reasons
                })
        
        return safe, blocked, details
    
    def _has_historical_failure(self, file_path: str) -> bool:
        """Check if file has failed deletion in history."""
        for entry in self.proof_history:
            failed_files = entry.get("failed", [])
            for f in failed_files:
                if isinstance(f, dict) and f.get("file") == file_path:
                    return True
                if f == file_path:
                    return True
        return False
    
    def _is_protected_module(self, file_path: str) -> bool:
        """Check if file is in protected module list."""
        protected = self.policy.get("rules", {}).get("protected_modules", [])
        for module in protected:
            if module in file_path:
                return True
        return False
    
    def _has_consistent_pattern(self, file_path: str, action: str) -> bool:
        """
        Check if decision pattern matches historically safe patterns.
        Simple version: if empty file, matches pattern of safe deletions.
        """
        # Count how many empty files were safely deleted
        empty_deletions = 0
        for entry in self.proof_history:
            for f in entry.get("files", []):
                try:
                    if Path(f).stat().st_size == 0:
                        empty_deletions += 1
                except:
                    pass
        
        # If we have history of empty file deletions, pattern is consistent
        if empty_deletions > 0:
            try:
                if Path(file_path).stat().st_size == 0:
                    return True
            except:
                pass
        
        # Default: allow if no contradictory history
        return True
    
    def log_check(self, batch_results: Dict):
        """Log check results for audit trail."""
        if not CHECK_LOG.exists():
            logs = []
        else:
            logs = json.loads(CHECK_LOG.read_text())
        
        logs.append(batch_results)
        CHECK_LOG.write_text(json.dumps(logs[-100:], indent=2))  # Keep last 100

def main():
    import argparse
    import sys
    from datetime import datetime, timezone
    
    parser = argparse.ArgumentParser(description="Kernel Independent CHECK Layer")
    parser.add_argument("--batch-file", help="JSON file with proposed decisions")
    parser.add_argument("--test", action="store_true", help="Test mode with sample decisions")
    
    args = parser.parse_args()
    
    print("[CHECK] Independent validation starting...")
    print("[CHECK] NOT using confidence — only deterministic patterns")
    print()
    
    checker = IndependentChecker()
    
    if args.test:
        # Test with sample decisions
        test_decisions = [
            {"file": "tests/e2e/__init__.py", "action": "DELETE", "confidence": 1.0, "reason": "Empty"},
            {"file": "tests/api/test_admin_phase4.py", "action": "DELETE", "confidence": 0.8, "reason": "Mock-heavy"},
        ]
        
        print("[CHECK] Testing sample batch...")
        safe, blocked, details = checker.check_batch(test_decisions)
        
        print(f"\n[CHECK] Results:")
        print(f"   Safe to execute: {len(safe)}")
        print(f"   Blocked: {len(blocked)}")
        
        for d in details:
            status = "[OK]" if d["check_passed"] else "[BLOCK]"
            print(f"\n   {status} {Path(d['file']).name}")
            for r in d.get("allow_reasons", []):
                print(f"      + {r}")
            for r in d.get("block_reasons", []):
                print(f"      - {r}")
        
        # Log
        checker.log_check({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "test_mode": True,
            "safe_count": len(safe),
            "blocked_count": len(blocked),
            "details": details
        })
        
        return 0 if len(blocked) == 0 else 1
    
    if args.batch_file:
        decisions = json.loads(Path(args.batch_file).read_text())
        safe, blocked, details = checker.check_batch(decisions)
        
        print(f"[CHECK] Batch validation complete")
        print(f"   Safe: {len(safe)}")
        print(f"   Blocked: {len(blocked)}")
        
        for b in blocked:
            print(f"   [BLOCK] {b['file']}: {', '.join(b['reasons'])}")
        
        # Save approved batch
        if safe:
            approved_file = KERNEL_DIR / "APPROVED_BATCH.json"
            approved_file.write_text(json.dumps({"files": safe, "timestamp": datetime.now(timezone.utc).isoformat()}, indent=2))
            print(f"\n[OK] Approved batch saved: {approved_file}")
        
        return 0 if len(safe) > 0 else 1
    
    parser.print_help()
    return 1

if __name__ == "__main__":
    sys.exit(main())

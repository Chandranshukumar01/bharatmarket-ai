#!/usr/bin/env python3
"""
TEST GENERATION GATEKEEPER - Hard Enforcement

This script MUST be run before ANY test generation.
It enforces the freeze and prevents duplicate creation.

Usage:
    python scripts/test_governance/test_gatekeeper.py --pre-check
    python scripts/test_governance/test_gatekeeper.py --behavior-id UNIQUE_001
    python scripts/test_governance/test_gatekeeper.py --register-new

Exit codes:
    0 = APPROVED - can proceed
    1 = BLOCKED - freeze active or duplicate found
    2 = ERROR - configuration issue
"""

import argparse
import json
import sys
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple


class TestGatekeeper:
    """Enforces test generation freeze and prevents duplicates."""
    
    def __init__(self):
        self.root = Path("e:/MBA CSE project/bharatmarket-ai")
        self.registry_path = self.root / "memory/test/BEHAVIOR_REGISTRY.json"
        self.freeze_log_path = self.root / "memory/test/TEST_FREEZE_LOG.json"
        self.duplicate_detector = self.root / "scripts/test_governance/duplicate_detector.py"
        
    def load_registry(self) -> Dict:
        """Load behavior registry."""
        if not self.registry_path.exists():
            print("❌ ERROR: Behavior registry not found")
            sys.exit(2)
        return json.loads(self.registry_path.read_text())
    
    def load_freeze_log(self) -> Dict:
        """Load freeze log."""
        if not self.freeze_log_path.exists():
            print("❌ ERROR: Freeze log not found")
            sys.exit(2)
        return json.loads(self.freeze_log_path.read_text())
    
    def check_freeze_status(self) -> Tuple[bool, str]:
        """Check if freeze is active. Returns (is_frozen, reason)."""
        freeze_log = self.load_freeze_log()
        schema = freeze_log.get("_schema", {})
        rules = freeze_log.get("freeze_rules", {})
        
        freeze_active = schema.get("freeze_status") == "ACTIVE"
        freeze_reason = schema.get("freeze_reason", "Unknown")
        new_tests_allowed = rules.get("new_tests_allowed", False)
        
        if freeze_active and not new_tests_allowed:
            return True, freeze_reason
        return False, ""
    
    def check_behavior_exists(self, behavior_id: str) -> Tuple[bool, Optional[Dict]]:
        """Check if behavior ID already exists."""
        registry = self.load_registry()
        behaviors = registry.get("behaviors", {})
        
        for key, behavior in behaviors.items():
            if behavior.get("behavior_id") == behavior_id:
                return True, behavior
        return False, None
    
    def check_duplicate_detector(self) -> Tuple[bool, List[str]]:
        """Run duplicate detector and check for issues."""
        import subprocess
        
        try:
            result = subprocess.run(
                ["python", str(self.duplicate_detector), "--check"],
                capture_output=True,
                text=True,
                cwd=str(self.root)
            )
            
            if result.returncode != 0:
                # Parse output for duplicate info
                duplicates = []
                for line in result.stdout.split("\n"):
                    if "DUPLICATE" in line or "duplicate" in line:
                        duplicates.append(line.strip())
                return True, duplicates
            return False, []
        except Exception as e:
            print(f"⚠️  Warning: Could not run duplicate detector: {e}")
            return False, []  # Allow on error (soft fail)
    
    def pre_check(self) -> int:
        """Run all pre-generation checks."""
        print("="*60)
        print("🛡️  TEST GENERATION GATEKEEPER")
        print("="*60)
        
        # Check 1: Freeze status
        print("\n[1/4] Checking freeze status...")
        is_frozen, reason = self.check_freeze_status()
        if is_frozen:
            print(f"❌ BLOCKED: Test generation freeze is ACTIVE")
            print(f"   Reason: {reason}")
            print(f"   See: memory/test/TEST_FREEZE_LOG.json")
            return 1
        print("✅ Freeze not active")
        
        # Check 2: Duplicate detector
        print("\n[2/4] Running duplicate detector...")
        has_duplicates, dup_info = self.check_duplicate_detector()
        if has_duplicates:
            print(f"❌ BLOCKED: Duplicates detected")
            for info in dup_info[:5]:
                print(f"   {info}")
            return 1
        print("✅ No duplicates detected")
        
        # Check 3: Registry health
        print("\n[3/4] Validating behavior registry...")
        registry = self.load_registry()
        behaviors = registry.get("behaviors", {})
        if not behaviors:
            print("⚠️  Warning: Registry is empty")
        else:
            print(f"✅ Registry loaded: {len(behaviors)} behaviors")
        
        # Check 4: Coverage status
        print("\n[4/4] Checking coverage metrics...")
        coverage = registry.get("behavior_coverage", {})
        total_tests = coverage.get("total_tests_found", 0)
        mapped = coverage.get("behaviors_mapped", 0)
        pct = coverage.get("coverage_percentage", 0)
        print(f"   Total tests: {total_tests}")
        print(f"   Mapped to behaviors: {mapped} ({pct}%)")
        
        if pct < 10:
            print(f"⚠️  Warning: Low behavior coverage ({pct}%)")
            print(f"   Consider adding BEHAVIOR_IDs to existing tests first")
        
        print("\n" + "="*60)
        print("✅ ALL CHECKS PASSED - Generation approved")
        print("="*60)
        return 0
    
    def check_behavior_id(self, behavior_id: str) -> int:
        """Check if specific behavior ID can be used."""
        print(f"\n🔍 Checking behavior ID: {behavior_id}")
        
        # Validate format
        if not re.match(r'^[A-Z]+_\d+$', behavior_id):
            print(f"❌ Invalid format: {behavior_id}")
            print(f"   Expected: DOMAIN_001 format")
            return 1
        
        exists, existing = self.check_behavior_exists(behavior_id)
        if exists:
            print(f"❌ BEHAVIOR_ID '{behavior_id}' ALREADY EXISTS")
            print(f"   Existing test: {existing.get('test_file')}::{existing.get('test_function')}")
            print(f"   Description: {existing.get('description')}")
            print(f"\n🚫 BLOCKED: Cannot create duplicate behavior")
            return 1
        
        print(f"✅ BEHAVIOR_ID '{behavior_id}' is available")
        return 0
    
    def register_new_behavior(self, behavior_id: str, description: str, 
                              domain: str, entity: str, action: str) -> int:
        """Register a new behavior BEFORE creating test."""
        print(f"\n📝 Registering new behavior: {behavior_id}")
        
        # Check freeze
        is_frozen, reason = self.check_freeze_status()
        if is_frozen:
            print(f"❌ BLOCKED: Cannot register new behavior during freeze")
            print(f"   Reason: {reason}")
            return 1
        
        # Check if exists
        exists, _ = self.check_behavior_exists(behavior_id)
        if exists:
            print(f"❌ BLOCKED: Behavior ID already exists")
            return 1
        
        # Add to registry
        registry = self.load_registry()
        behavior_key = f"{domain}.{entity}.{action}"
        
        registry["behaviors"][behavior_key] = {
            "behavior_id": behavior_id,
            "description": description,
            "domain": domain,
            "entity": entity,
            "action": action,
            "test_file": "PENDING",
            "test_function": "PENDING",
            "layer": "unit",
            "status": "pending_implementation",
            "created_at": "2026-04-25",
            "approved": True
        }
        
        # Update freeze log
        freeze_log = self.load_freeze_log()
        freeze_log["approved_behaviors"].append({
            "behavior_id": behavior_id,
            "description": description,
            "approved_at": "2026-04-25",
            "approved_by": "gatekeeper"
        })
        
        # Save both
        self.registry_path.write_text(json.dumps(registry, indent=2))
        self.freeze_log_path.write_text(json.dumps(freeze_log, indent=2))
        
        print(f"✅ Behavior '{behavior_id}' registered successfully")
        print(f"   You may now implement the test")
        print(f"   Update test_file and test_function after implementation")
        return 0


def main():
    parser = argparse.ArgumentParser(
        description="Test Generation Gatekeeper - Hard enforcement"
    )
    parser.add_argument(
        "--pre-check",
        action="store_true",
        help="Run all pre-generation checks"
    )
    parser.add_argument(
        "--behavior-id",
        type=str,
        help="Check if behavior ID is available"
    )
    parser.add_argument(
        "--register-new",
        action="store_true",
        help="Register new behavior (requires --behavior-id, --description, --domain, --entity, --action)"
    )
    parser.add_argument("--description", type=str, help="Behavior description")
    parser.add_argument("--domain", type=str, help="Domain (e.g., 'ai.cost_tracking')")
    parser.add_argument("--entity", type=str, help="Entity being tested")
    parser.add_argument("--action", type=str, help="Action being tested")
    
    args = parser.parse_args()
    
    gatekeeper = TestGatekeeper()
    
    if args.pre_check:
        sys.exit(gatekeeper.pre_check())
    
    elif args.behavior_id and not args.register_new:
        sys.exit(gatekeeper.check_behavior_id(args.behavior_id))
    
    elif args.register_new:
        if not all([args.behavior_id, args.description, args.domain, args.entity, args.action]):
            print("❌ Missing required arguments for --register-new")
            print("   Required: --behavior-id, --description, --domain, --entity, --action")
            sys.exit(2)
        sys.exit(gatekeeper.register_new_behavior(
            args.behavior_id, args.description, args.domain, args.entity, args.action
        ))
    
    else:
        parser.print_help()
        sys.exit(2)


if __name__ == "__main__":
    main()

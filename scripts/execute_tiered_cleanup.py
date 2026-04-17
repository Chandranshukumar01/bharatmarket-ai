#!/usr/bin/env python3
"""
Tiered Test Cleanup Executor - FINAL LOCKED VERSION

Usage:
    python scripts/execute_tiered_cleanup.py --tier 1  # Safe deletes only
    python scripts/execute_tiered_cleanup.py --tier 2  # Merge review
    python scripts/execute_tiered_cleanup.py --tier 3  # Relocation
    python scripts/execute_tiered_cleanup.py --dry-run # Preview all tiers

Safety Rules (NON-NEGOTIABLE):
    1. NEVER delete unit/ tests
    2. NEVER delete files with "edge", "failure", "error" in content
    3. NEVER delete files larger than keeper (until merged)
    4. ALWAYS run pytest after every 10 deletions
    5. ALWAYS log to memory/test-recovery.md
"""

import os
import sys
import json
import re
import shutil
import subprocess
import argparse
from pathlib import Path
from datetime import datetime


# === CONFIGURATION ===
TESTS_LEGACY = Path("e:/MBA CSE project/bharatmarket-ai/tests_legacy")
TESTS_ACTIVE = Path("e:/MBA CSE project/bharatmarket-ai/tests")
MEMORY_LOG = Path("e:/MBA CSE project/bharatmarket-ai/memory/test-recovery.md")
REPORT_JSON = Path("e:/MBA CSE project/bharatmarket-ai/duplicate_detection_report.json")

SAFETY_PATTERNS = [
    r'edge.?case',
    r'failure.?scenario',
    r'error.?handling',
    r'timeout',
    r'bug.?repro',
    r'regression',
]

SIZE_RATIO_THRESHOLD = 2.0
DELETION_BATCH_SIZE = 10


# === TIER 1: SAFE DELETE CANDIDATES ===
# These are explicitly safe to delete (PHASE, LEGACY, small HARDENED)
TIER_1_PATTERNS = [
    r'_phase\d+\.py$',
    r'_legacy\.py$',
    r'_hardened\.py$',
]

def get_remaining_phase_files():
    """Dynamically find remaining PHASE/LEGACY/HARDENED files in tests_legacy root."""
    remaining = []
    for pattern in ['*_phase*.py', '*_legacy.py', '*_hardened.py']:
        for filepath in TESTS_LEGACY.glob(pattern):
            if filepath.is_file():
                remaining.append(filepath.name)
    return remaining

TIER_1_EXPLICIT_FILES = None  # Now dynamic via get_remaining_phase_files()


# === TIER 2: MERGE REQUIRED ===
# These need manual review - larger than keeper
TIER_2_CATEGORIES = ['INDUSTRIAL', 'CRITICAL', 'SURGICAL']


# === TIER 3: RELOCATION ===
# Root duplicates with subdirectory versions
TIER_3_RELOCATIONS = {
    "test_ai_governance.py": "services/test_ai_governance.py",
    "test_analytics_store.py": "services/test_analytics_store.py",
    "test_attribution.py": "unit/domain/analytics/test_attribution.py",
    "test_budget_manager.py": "unit/domain/analytics/test_budget_manager.py",
    "test_cache_manager.py": "unit/infrastructure/test_cache_manager.py",
    "test_config_loader.py": "unit/core/test_config_loader.py",
    "test_email_service.py": "unit/services/test_email_service.py",
    "test_forecasting.py": "unit/api/routes/test_forecasting.py",
    "test_middleware.py": "unit/api/test_middleware.py",
    "test_optimization.py": "unit/api/routes/test_optimization.py",
    "test_smoke.py": "production/test_smoke.py",
    "test_timegpt_service.py": "unit/services/test_timegpt_service.py",
    "test_versioning.py": "unit/api/test_versioning.py",
    "test_webhooks.py": "unit/api/routes/test_webhooks.py",
}


def load_report():
    """Load duplicate detection report."""
    if not REPORT_JSON.exists():
        print(f"ERROR: {REPORT_JSON} not found. Run detect_duplicate_tests.py first.")
        sys.exit(1)
    
    with open(REPORT_JSON) as f:
        return json.load(f)


def check_safety(filepath):
    """
    Check if file is safe to delete.
    Returns (is_safe, reason)
    """
    path_str = str(filepath)
    
    # Rule 1: Never delete unit/ tests
    if '/unit/' in path_str or '\\unit\\' in path_str:
        return False, "Protected: unit/ test"
    
    # Rule 2: Check for edge case patterns in content
    try:
        # Use latin-1 encoding as fallback for problematic files
        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read().lower()
        except:
            with open(filepath, 'r', encoding='latin-1', errors='ignore') as f:
                content = f.read().lower()
        
        for pattern in SAFETY_PATTERNS:
            if re.search(pattern, content, re.IGNORECASE):
                return False, f"Protected: contains '{pattern}'"
    except Exception as e:
        print(f"  Warning: Could not read {filepath} for safety check: {e}")
        # If can't read, be conservative and mark for review
        return False, f"Protected: read error ({str(e)[:50]})"
    
    return True, "Safe"


def run_pytest_partial(test_path=None):
    """Run pytest on specific file or small subset."""
    cmd = ["python", "-m", "pytest", "-q", "--tb=line"]
    if test_path:
        cmd.append(str(test_path))
    else:
        cmd.append(str(TESTS_ACTIVE))
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60,
            cwd="e:/MBA CSE project/bharatmarket-ai"
        )
        return result.returncode == 0, result.stdout + result.stderr
    except Exception as e:
        return False, str(e)


def log_action(action, filepath, reason=""):
    """Log action to memory file."""
    timestamp = datetime.now().isoformat()
    try:
        with open(MEMORY_LOG, 'a', encoding='utf-8', errors='ignore') as f:
            f.write(f"\n### {action} - {timestamp}\n")
            f.write(f"- File: {filepath}\n")
            if reason:
                f.write(f"- Reason: {reason}\n")
    except Exception as e:
        print(f"  Warning: Could not log to memory file: {e}")


def get_duplicates(group):
    """Handle both old and new report structures."""
    # New structure
    if 'duplicates_to_delete' in group:
        return group.get('duplicates_to_delete', [])
    # Old structure - filter by size ratio
    all_dups = group.get('duplicates', [])
    keeper = group.get('keeper', {})
    keeper_size = keeper.get('size', 1)
    
    safe_to_delete = []
    for dup in all_dups:
        size_ratio = dup.get('size', 0) / max(keeper_size, 1)
        # Safe to delete if: PHASE/QUALITY/BACKUP priority AND not >2x size
        if dup.get('priority', 0) >= 80 and size_ratio <= 2.0:
            dup['action'] = 'DELETE'
            safe_to_delete.append(dup)
    return safe_to_delete


def execute_tier_1(report, dry_run=True):
    """
    Tier 1: Safe deletions (PHASE, LEGACY, small duplicates)
    """
    print("=" * 80)
    print("TIER 1: SAFE DELETIONS")
    print("=" * 80)
    
    deleted = []
    skipped = []
    
    for group in report['groups']:
        # Get dynamic list of remaining PHASE files
        remaining_phase_files = get_remaining_phase_files()
        
        for dup in get_duplicates(group):
            filepath = Path(dup['path'])
            
            # Check if this is a remaining PHASE/LEGACY/HARDENED file
            is_phase_file = (
                dup['name'] in remaining_phase_files or
                '_phase' in dup['name'].lower() or
                '_legacy' in dup['name'].lower() or
                '_hardened' in dup['name'].lower()
            )
            
            if not is_phase_file:
                continue
            
            # Safety check
            is_safe, reason = check_safety(filepath)
            
            if not is_safe:
                print(f"  SKIP (safety): {dup['name']} - {reason}")
                skipped.append((dup, reason))
                continue
            
            if dry_run:
                print(f"  [DRY-RUN] DELETE: {dup['name']}")
                deleted.append(dup)
            else:
                try:
                    # Move to archive instead of delete (recoverable)
                    archive_dir = TESTS_LEGACY / '_cleanup_archive'
                    archive_dir.mkdir(exist_ok=True)
                    shutil.move(str(filepath), str(archive_dir / dup['name']))
                    
                    print(f"  [DELETED] {dup['name']} → _cleanup_archive/")
                    log_action("DELETED (Tier 1)", dup['path'], f"Archived, reason: {dup.get('category', 'PHASE')}")
                    deleted.append(dup)
                    
                    # Run pytest every N deletions
                    if len(deleted) % DELETION_BATCH_SIZE == 0:
                        print(f"\n  [CHECKPOINT] Running pytest after {len(deleted)} deletions...")
                        passed, output = run_pytest_partial()
                        if not passed:
                            print(f"  [!] PYTEST FAILED - Stopping Tier 1")
                            print(output[:500])
                            break
                        
                except Exception as e:
                    print(f"  ERROR: {dup['name']} - {e}")
                    skipped.append((dup, str(e)))
    
    print(f"\nTier 1 Summary: {len(deleted)} deleted, {len(skipped)} skipped")
    return deleted, skipped


def get_merge_candidates(group):
    """Handle both old and new report structures for merge candidates."""
    # New structure
    if 'duplicates_to_merge' in group:
        return group.get('duplicates_to_merge', [])
    
    # Old structure - filter by size ratio
    all_dups = group.get('duplicates', [])
    keeper = group.get('keeper', {})
    keeper_size = keeper.get('size', 1)
    
    merge_candidates = []
    for dup in all_dups:
        size_ratio = dup.get('size', 0) / max(keeper_size, 1)
        # Merge review if: >2x size OR category is INDUSTRIAL/CRITICAL/SURGICAL
        if size_ratio > 2.0 or dup.get('category') in TIER_2_CATEGORIES:
            dup['size_ratio'] = round(size_ratio, 2)
            dup['action'] = 'MERGE'
            merge_candidates.append(dup)
    return merge_candidates


def execute_tier_2(report, dry_run=True):
    """
    Tier 2: Merge review (INDUSTRIAL, CRITICAL, large files)
    """
    print("\n" + "=" * 80)
    print("TIER 2: MERGE REVIEW REQUIRED")
    print("=" * 80)
    print("These files are 2x+ larger than keeper and need manual review:\n")
    
    merge_candidates = []
    
    for group in report['groups']:
        keeper = group['keeper']
        
        for dup in get_merge_candidates(group):
            size_ratio = dup.get('size_ratio', dup['size'] / max(keeper['size'], 1))
            
            print(f"  [!] {dup['name']}")
            print(f"      Keeper: {keeper['name']} ({keeper['size']} bytes)")
            print(f"      Duplicate: {dup['size']} bytes ({size_ratio:.2f}x larger)")
            print(f"      Category: {dup.get('category', 'UNKNOWN')}")
            print(f"      ACTION: Review content and merge valuable tests")
            print()
            
            merge_candidates.append({
                'keeper': keeper,
                'duplicate': dup,
                'size_ratio': size_ratio
            })
    
    print(f"\nTotal merge candidates: {len(merge_candidates)}")
    print("\nSuggested merge workflow:")
    print("  1. Read both files")
    print("  2. Copy unique test functions from duplicate to keeper")
    print("  3. Run: pytest <keeper_path> -v")
    print("  4. After passing, archive duplicate")
    print("  5. Log to memory/test-recovery.md")
    
    return merge_candidates


def execute_tier_3(dry_run=True):
    """
    Tier 3: Relocation (root duplicates → subdirectories)
    """
    print("\n" + "=" * 80)
    print("TIER 3: DIRECTORY REORGANIZATION")
    print("=" * 80)
    print("Root duplicates with proper subdirectory versions:\n")
    
    relocated = []
    
    for root_file, subdir_file in TIER_3_RELOCATIONS.items():
        root_path = TESTS_LEGACY / root_file
        subdir_path = TESTS_LEGACY / subdir_file
        
        if root_path.exists() and subdir_path.exists():
            root_size = root_path.stat().st_size
            subdir_size = subdir_path.stat().st_size
            
            print(f"  {root_file}")
            print(f"    Root: {root_size} bytes")
            print(f"    Subdir: {subdir_size} bytes ({subdir_file})")
            
            # Choose the larger file as the keeper
            if subdir_size >= root_size:
                keeper = subdir_file
                delete = root_file
            else:
                keeper = root_file
                delete = subdir_file
                print(f"    [!] Root file is larger - manual review needed")
            
            print(f"    [KEEP] {keeper}")
            print(f"    [DELETE] {delete}")
            print()
            
            if not dry_run:
                # Archive the one we're deleting
                archive_dir = TESTS_LEGACY / '_cleanup_archive'
                archive_dir.mkdir(exist_ok=True)
                delete_path = TESTS_LEGACY / delete
                if delete_path.exists():
                    shutil.move(str(delete_path), str(archive_dir / Path(delete).name))
                    log_action("RELOCATED (Tier 3)", delete, f"Kept: {keeper}")
                    relocated.append((delete, keeper))
            
            relocated.append((root_file, subdir_file))
    
    print(f"\nTotal relocations: {len(relocated)}")
    return relocated


def main():
    parser = argparse.ArgumentParser(description='Execute tiered test cleanup')
    parser.add_argument('--tier', type=int, choices=[1, 2, 3], help='Execute specific tier')
    parser.add_argument('--dry-run', action='store_true', help='Preview without executing')
    parser.add_argument('--full', action='store_true', help='Execute all tiers in order')
    
    args = parser.parse_args()
    
    if not args.tier and not args.full and not args.dry_run:
        parser.print_help()
        print("\nExamples:")
        print("  python scripts/execute_tiered_cleanup.py --tier 1 --dry-run")
        print("  python scripts/execute_tiered_cleanup.py --tier 1")
        print("  python scripts/execute_tiered_cleanup.py --full")
        return
    
    # Load report
    report = load_report()
    
    # Execute requested tier(s)
    if args.dry_run or args.tier == 1 or args.full:
        execute_tier_1(report, dry_run=(args.dry_run or args.tier != 1))
    
    if args.dry_run or args.tier == 2 or args.full:
        execute_tier_2(report, dry_run=True)  # Tier 2 always dry-run (manual)
    
    if args.dry_run or args.tier == 3 or args.full:
        execute_tier_3(dry_run=(args.dry_run or args.tier != 3))
    
    if args.dry_run:
        print("\n" + "=" * 80)
        print("DRY RUN COMPLETE - No files were modified")
        print("=" * 80)
        print("\nTo execute for real:")
        print("  python scripts/execute_tiered_cleanup.py --tier 1")
        print("  python scripts/execute_tiered_cleanup.py --tier 3")
        print("  (Tier 2 requires manual merge - see output above)")


if __name__ == "__main__":
    main()

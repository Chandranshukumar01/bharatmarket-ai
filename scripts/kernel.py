#!/usr/bin/env python3
"""
AI Memory Kernel Runtime — Minimal Production Agent Runtime

Core loop: STATE → POLICY → decide() → execute() → log() → update STATE

Only 3 persisted artifacts:
  1. STATE.json      (truth snapshot)
  2. POLICY.json     (immutable rules)
  3. PROOF.log       (append-only history)

Execution rule:
  policy.allows(action(state)) → execute(action) → log(action, result)

~200 lines. Deterministic. Deployable.
"""

import hashlib
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

KERNEL_DIR = Path("memory/KERNEL")
STATE_FILE = KERNEL_DIR / "STATE.json"
POLICY_FILE = KERNEL_DIR / "POLICY.json"
PROOF_FILE = KERNEL_DIR / "PROOF.log"

# ═══════════════════════════════════════════════════════════════════════════════
# 1. STATE (Truth Snapshot)
# ═══════════════════════════════════════════════════════════════════════════════


def snapshot_state() -> dict:
    """Create immutable STATE snapshot with cryptographic hash."""
    files = {}
    for test_file in Path("tests").rglob("test_*.py"):
        stat = test_file.stat()
        files[str(test_file)] = {"size": stat.st_size, "mtime": stat.st_mtime}

    state_data = {
        "timestamp": datetime.now(UTC).isoformat(),
        "files": files,
        "file_count": len(files),
    }

    # Compute hash
    hash_input = json.dumps(files, sort_keys=True, separators=(",", ":"))
    state_data["hash"] = hashlib.sha256(hash_input.encode()).hexdigest()[:16]

    KERNEL_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state_data, indent=2))
    return state_data


def load_state() -> dict | None:
    """Load current STATE."""
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return None


# ═══════════════════════════════════════════════════════════════════════════════
# 2. POLICY (Immutable Rules)
# ═══════════════════════════════════════════════════════════════════════════════

DEFAULT_POLICY = {
    "version": "1.0.0",
    "rules": {
        "min_coverage_percent": 8.5,
        "max_deletions_per_batch": 20,
        "safe_to_delete": [
            {"condition": "size == 0", "action": "DELETE", "reason": "Empty file"},
            {"condition": "mocks >= 8 AND no_db", "action": "DELETE", "reason": "Mock-heavy"},
        ],
        "protected_modules": ["domain.validators", "services.attribution"],
    },
}


def init_policy():
    """Initialize POLICY if not exists."""
    KERNEL_DIR.mkdir(parents=True, exist_ok=True)
    if not POLICY_FILE.exists():
        POLICY_FILE.write_text(json.dumps(DEFAULT_POLICY, indent=2))


def load_policy() -> dict:
    """Load current POLICY."""
    if not POLICY_FILE.exists():
        init_policy()
    return json.loads(POLICY_FILE.read_text())


# ═══════════════════════════════════════════════════════════════════════════════
# 3. DECIDE (Function, Not File)
# ═══════════════════════════════════════════════════════════════════════════════


def decide(state: dict, policy: dict) -> list[dict]:
    """
    DECISION is a function, not a persisted layer.

    Returns action set: [{"file": path, "action": "DELETE|KEEP", "reason": str}]
    """
    actions = []

    for file_path, file_info in state.get("files", {}).items():
        action = classify_file(file_path, file_info, policy)
        if action:
            actions.append(action)

    return actions


def classify_file(file_path: str, file_info: dict, policy: dict) -> dict | None:
    """Classify single file against POLICY rules."""

    # Rule 1: Empty files
    if file_info.get("size", 0) == 0:
        return {
            "file": file_path,
            "action": "DELETE",
            "reason": "Empty file (0 bytes)",
            "confidence": 1.0,
        }

    # Rule 2: Mock-heavy (heuristic check)
    try:
        content = Path(file_path).read_text(errors="ignore")
        mock_count = content.count("@patch") + content.count("Mock()") + content.count("mock_")

        if mock_count >= 8:
            return {
                "file": file_path,
                "action": "DELETE",
                "reason": f"Mock-heavy ({mock_count} mocks)",
                "confidence": 0.8,
            }
        elif mock_count >= 3:
            return {
                "file": file_path,
                "action": "REVIEW",
                "reason": f"Moderate mocks ({mock_count})",
                "confidence": 0.5,
            }
    except:
        pass

    # Default: KEEP
    return {
        "file": file_path,
        "action": "KEEP",
        "reason": "No deletion criteria",
        "confidence": 0.3,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# 4. VALIDATE (Policy Gate)
# ═══════════════════════════════════════════════════════════════════════════════


def validate_execution(state: dict, policy: dict, actions: list[dict]) -> tuple[bool, list[str]]:
    """
    Validate execution against POLICY.
    Returns (is_valid, error_messages).
    """
    errors = []

    # Check 1: STATE exists
    if not state:
        errors.append("No STATE found. Run 'snapshot' first.")

    # Check 2: Policy version
    if not policy.get("version"):
        errors.append("POLICY missing version.")

    # Check 3: Deletion count
    delete_count = sum(1 for a in actions if a["action"] == "DELETE")
    max_deletions = policy.get("rules", {}).get("max_deletions_per_batch", 20)
    if delete_count > max_deletions:
        errors.append(f"Too many deletions ({delete_count} > {max_deletions}).")

    # Check 4: Protected modules
    protected = policy.get("rules", {}).get("protected_modules", [])
    for action in actions:
        if action["action"] == "DELETE":
            for module in protected:
                if module in action["file"]:
                    errors.append(f"Protected module: {module} in {action['file']}")

    return len(errors) == 0, errors


# ═══════════════════════════════════════════════════════════════════════════════
# 5. EXECUTE (Deterministic Action)
# ═══════════════════════════════════════════════════════════════════════════════


def execute_actions(actions: list[dict], dry_run: bool = True) -> dict:
    """
    Execute validated actions.
    Returns execution results for PROOF logging.
    """
    state = load_state()
    policy = load_policy()

    # Validate first
    is_valid, errors = validate_execution(state, policy, actions)
    if not is_valid:
        return {"success": False, "errors": errors}

    results = {
        "timestamp": datetime.now(UTC).isoformat(),
        "state_hash": state["hash"] if state else "unknown",
        "dry_run": dry_run,
        "deleted": [],
        "failed": [],
        "skipped": [],
    }

    for action in actions:
        if action["action"] != "DELETE":
            results["skipped"].append(action["file"])
            continue

        if dry_run:
            results["deleted"].append(action["file"])
            continue

        # Real execution
        try:
            subprocess.run(["git", "rm", action["file"]], check=True, capture_output=True)
            results["deleted"].append(action["file"])
        except Exception as e:
            results["failed"].append({"file": action["file"], "error": str(e)})

    return results


# ═══════════════════════════════════════════════════════════════════════════════
# 6. PROOF (Append-Only Log)
# ═══════════════════════════════════════════════════════════════════════════════


def log_execution(results: dict):
    """Append execution results to PROOF log."""
    entry = {
        "timestamp": results.get("timestamp", datetime.now(UTC).isoformat()),
        "state_hash": results.get("state_hash", "unknown"),
        "dry_run": results.get("dry_run", True),
        "deleted_count": len(results.get("deleted", [])),
        "failed_count": len(results.get("failed", [])),
        "files": results.get("deleted", []),
    }

    # Append-only
    with open(PROOF_FILE, "a") as f:
        f.write(json.dumps(entry) + "\n")


def load_proof() -> list[dict]:
    """Load execution history."""
    entries = []
    if PROOF_FILE.exists():
        for line in PROOF_FILE.read_text().strip().split("\n"):
            if line:
                entries.append(json.loads(line))
    return entries


# ═══════════════════════════════════════════════════════════════════════════════
# CLI
# ═══════════════════════════════════════════════════════════════════════════════


def main():
    import argparse

    parser = argparse.ArgumentParser(description="AI Memory Kernel Runtime")
    subparsers = parser.add_subparsers(dest="cmd")

    subparsers.add_parser("init", help="Initialize kernel")
    subparsers.add_parser("snapshot", help="Create STATE snapshot")
    subparsers.add_parser("analyze", help="Analyze and decide actions")
    subparsers.add_parser("validate", help="Validate against POLICY")
    subparsers.add_parser("execute", help="Execute validated deletions")
    subparsers.add_parser("status", help="Show kernel status")
    subparsers.add_parser("history", help="Show execution history")

    args = parser.parse_args()

    if args.cmd == "init":
        init_policy()
        print("[OK] Kernel initialized")
        print(f"   STATE: {STATE_FILE}")
        print(f"   POLICY: v{DEFAULT_POLICY['version']}")
        print(f"   PROOF: {PROOF_FILE}")

    elif args.cmd == "snapshot":
        state = snapshot_state()
        print(f"[OK] STATE snapshot: {state['hash']}")
        print(f"   Files: {state['file_count']}")

    elif args.cmd == "analyze":
        state = load_state()
        policy = load_policy()
        if not state:
            print("[FAIL] No STATE. Run 'snapshot' first.")
            return

        actions = decide(state, policy)
        deletes = [a for a in actions if a["action"] == "DELETE"]
        reviews = [a for a in actions if a["action"] == "REVIEW"]

        print("[OK] DECIDE complete")
        print(f"   DELETE: {len(deletes)}")
        print(f"   REVIEW: {len(reviews)}")
        for d in deletes[:3]:
            print(f"   - {Path(d['file']).name}: {d['reason']}")
        if len(deletes) > 3:
            print(f"   ... and {len(deletes) - 3} more")

    elif args.cmd == "validate":
        state = load_state()
        policy = load_policy()
        actions = decide(state, policy) if state else []

        is_valid, errors = validate_execution(state, policy, actions)
        if is_valid:
            print("[OK] VALIDATE passed")
            print(f"   STATE: {state['hash'][:16]}...")
            print(f"   POLICY: v{policy['version']}")
            print(
                f"   Actions: {len(actions)} (DELETE: {sum(1 for a in actions if a['action'] == 'DELETE')})"
            )
        else:
            print("[FAIL] VALIDATE failed:")
            for e in errors:
                print(f"   - {e}")

    elif args.cmd == "execute":
        state = load_state()
        policy = load_policy()
        actions = decide(state, policy) if state else []

        # Filter to DELETE only
        delete_actions = [a for a in actions if a["action"] == "DELETE"]

        if not delete_actions:
            print("No DELETE actions. Run 'analyze' first.")
            return

        print(f"[EXEC] EXECUTING {len(delete_actions)} deletions...")
        results = execute_actions(delete_actions, dry_run=False)

        if results["success"]:
            log_execution(results)
            print("[OK] EXECUTE complete")
            print(f"   Deleted: {len(results['deleted'])}")
            print(f"   Failed: {len(results['failed'])}")
        else:
            print("[FAIL] EXECUTE failed:")
            for e in results.get("errors", []):
                print(f"   - {e}")

    elif args.cmd == "status":
        state = load_state()
        policy = load_policy()

        print("[STAT] Kernel Status")
        print(
            f"   STATE: {state['hash'][:16] if state else 'None'}... ({state['file_count'] if state else 0} files)"
        )
        print(f"   POLICY: v{policy.get('version', 'unknown')}")

        proof = load_proof()
        if proof:
            last = proof[-1]
            print(f"   Last execution: {last['timestamp'][:10]} ({last['deleted_count']} deleted)")

    elif args.cmd == "history":
        proof = load_proof()
        print(f"[HIST] Execution History ({len(proof)} entries)")
        for entry in proof[-5:]:
            print(
                f"   {entry['timestamp'][:16]}: {entry['deleted_count']} deleted (dry={entry.get('dry_run', True)})"
            )

    else:
        parser.print_help()


if __name__ == "__main__":
    main()

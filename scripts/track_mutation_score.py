import json
import os
import sys
from datetime import datetime, UTC
from pathlib import Path

HISTORY_FILE = Path("memory/test/MUTATION_SCORE_HISTORY.json")

def load_history() -> list:
    if HISTORY_FILE.exists():
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            return []
    return []

def save_history(history: list):
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)

def record_score(score: float, run_type: str = "core_sweep"):
    """Record a new mutation score and check for silent decay."""
    history = load_history()
    
    entry = {
        "timestamp": datetime.now(UTC).isoformat(),
        "score": score,
        "run_type": run_type
    }
    
    history.append(entry)
    save_history(history)
    
    print(f"[OK] Recorded mutation score: {score}% ({run_type})")
    
    # Check for decay
    if len(history) >= 2:
        previous_score = history[-2]["score"]
        if score < previous_score:
            print(f"[WARNING] Mutation score decayed from {previous_score}% to {score}%.")
            print("   This indicates a silent reintroduction of mock entropy or uncovered logic.")
            sys.exit(1)
        else:
            print("[STABLE] Stability Insurance: Mutation score is stable or improving.")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: py -3.12 scripts/track_mutation_score.py <score> [run_type]")
        sys.exit(1)
        
    score = float(sys.argv[1])
    run_type = sys.argv[2] if len(sys.argv) > 2 else "core_sweep"
    
    record_score(score, run_type)

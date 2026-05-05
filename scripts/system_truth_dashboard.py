import json
import os
import subprocess
from pathlib import Path
from datetime import datetime, UTC

def get_mutation_score_trend():
    history_file = Path("memory/test/MUTATION_SCORE_HISTORY.json")
    if not history_file.exists():
        return "Unknown", "No history found"
    
    try:
        with open(history_file, "r") as f:
            data = json.load(f)
        if not data:
            return "Unknown", "Empty history"
            
        latest = data[-1]["score"]
        trend = "Stable/Improving"
        if len(data) >= 2:
            prev = data[-2]["score"]
            if latest < prev:
                trend = f"Decaying (from {prev}%)"
        return f"{latest}%", trend
    except Exception as e:
        return "Error", str(e)

def count_mock_violations():
    # Run the enforce_no_mock_regression.py script and count violations
    env = os.environ.copy()
    env["PYTHONPATH"] = os.path.abspath("apps")
    
    result = subprocess.run(
        ["py", "-3.12", "scripts/enforce_no_mock_regression.py"],
        capture_output=True,
        text=True,
        env=env
    )
    
    # Parse the output to find the summary line: "[FAILED] Found X mock-illusion regression(s)."
    for line in result.stdout.splitlines():
        if "[FAILED] Found" in line:
            parts = line.split()
            for part in parts:
                if part.isdigit():
                    return int(part)
    return 0 if "[SUCCESS]" in result.stdout else "Unknown"

def analyze_test_classes():
    # Basic heuristic: if a test file imports 'mock' or uses 'patch', it's interacting/boundary
    # If not, it's state-based.
    state_based = 0
    interaction_based = 0
    
    target_dirs = ["tests/unit/domain", "tests/unit/core"]
    for d in target_dirs:
        base_path = Path(d)
        if not base_path.exists():
            continue
        for file_path in base_path.rglob("test_*.py"):
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
                # 'patch' or 'MagicMock' or 'AsyncMock' indicates interaction-based
                if "patch" in content or "MagicMock" in content or "AsyncMock" in content:
                    interaction_based += 1
                else:
                    state_based += 1
                    
    return state_based, interaction_based

def generate_dashboard():
    score, trend = get_mutation_score_trend()
    violations = count_mock_violations()
    state_based, interaction_based = analyze_test_classes()
    total_tests = state_based + interaction_based
    
    report = f"""# 🧩 MVTC v1.0 System Truth Dashboard
*Generated: {datetime.now(UTC).isoformat()}*

## 1. Mutation Resilience (Core Health)
- **Current Score**: {score}
- **Trend**: {trend}
- **Status**: {"🟢 PASSING" if "Stable" in trend or score == "100.0%" else "🔴 AT RISK"}

## 2. Mock Regression Status
- **Active Mock Illusions (Legacy)**: {violations}
- **Status**: {"🟡 YELLOW (Controlled Debt)" if isinstance(violations, int) and violations > 0 else "🟢 GREEN (Mock Free)"}
*(Note: These are legacy violations contained via boundary rules. The goal is to drive this to 0 over time, but not increase it).*

## 3. Test Classification Breakdown (Core/Domain)
- **Total Test Files**: {total_tests}
- **Pure State-Based / Fake-Based**: {state_based} ({round((state_based/total_tests)*100 if total_tests else 0, 1)}%)
- **Interaction/Boundary (Mocks Allowed)**: {interaction_based} ({round((interaction_based/total_tests)*100 if total_tests else 0, 1)}%)

## 4. Architecture Governance
- **Feature Contract Discipline**: Active
- **Mock Regression Guard**: Active
- **Mutation Tracker**: Active
"""
    
    # Save to artifact
    artifact_path = Path("artifacts/system_truth_dashboard.md")
    artifact_path.parent.mkdir(exist_ok=True)
    with open(artifact_path, "w", encoding="utf-8") as f:
        f.write(report)
        
    # Print safe version without emojis for Windows console
    safe_report = report.replace("🧩", "").replace("🟢", "[OK]").replace("🔴", "[FAIL]").replace("🟡", "[WARN]")
    print(safe_report)

if __name__ == "__main__":
    generate_dashboard()

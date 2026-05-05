import asyncio
import os
import random
import sys

# Ensure apps is in path
sys.path.append(os.path.abspath("apps"))


async def full_cycle():
    from apps.backend.domain.prediction.audit import get_audit_store
    from apps.backend.domain.prediction.simulator import get_prediction_simulator

    print("--- SYSTEM DRIFT ANALYSIS FULL CYCLE (MVTC v1.0) ---")

    # 1. POPULATE HISTORICAL TRUTH (Simulating last 20 real audit entries)
    store = get_audit_store()
    store.clear()

    cities = ["mumbai", "delhi", "bangalore", "chennai", "kolkata"]
    festivals = ["diwali", "holi", "ganesh_chaturthi", "eid", "christmas"]

    for i in range(20):
        city = random.choice(cities)
        fest = random.choice(festivals)
        sales = random.uniform(1000.0, 5000.0)

        # Historical Logic: 1.5x multiplier for all festivals
        hist_val = sales * 1.5
        store.record_prediction(
            inputs={
                "city": city,
                "festival": fest,
                "business_type": "retail",
                "historical_avg_daily_sales": sales,
            },
            result={
                "prediction": {"predicted_sales": hist_val},
                "confidence": 0.85,
                "cached_fallback": False,
            },
            explanation={
                "primary_driver": "Festival Multiplier (v1.0)",
                "data_lineage": "Computed",
            },
        )

    print(f"1. Setup: Populated {len(store.get_logs())} historical audit entries.")

    # 2. RUN REPLAY SIMULATOR (Comparing against Current/Evolved Logic)
    # Current Logic: Mumbai/Diwali has been upgraded to 1.6x multiplier
    async def evolved_orchestrator(city, festival, business_type, historical_avg_daily_sales):
        mult = 1.5
        if city == "mumbai" and festival == "diwali":
            mult = 1.6  # Logic Drift (Evolution)
        return {
            "prediction": {"predicted_sales": historical_avg_daily_sales * mult},
            "confidence": 0.9,
            "explanation": {"primary_driver": f"Multiplier ({mult}x)"},
        }

    simulator = get_prediction_simulator()
    drift_count = 0
    total_mag = 0.0
    logs = store.get_logs()

    print("2. Replay: Simulating execution against evolved logic...")

    for i in range(len(logs)):
        report = await simulator.replay_prediction(i, orchestration_fn=evolved_orchestrator)
        if report["drift"]["detected"]:
            drift_count += 1
            total_mag += report["drift"]["magnitude"]
            print(
                f"   [DRIFT] Entry {i}: {report['inputs']['city']}/{report['inputs']['festival']} drifted by {report['drift']['magnitude']:.2f}"
            )

    # 3. REPORT FINDINGS
    print("\n--- ANALYSIS SUMMARY ---")
    print(f"Total Runs: {len(logs)}")
    print(f"Deterministic Stable: {len(logs) - drift_count}")
    print(f"Logic Drift Detected: {drift_count}")

    if drift_count > 0:
        print("\nCONCLUSION: Intentional Logic Evolution detected in Mumbai/Diwali.")
        print(
            "ACTION: Validated Evolution. No regression found. Update explainability driver to reflect 1.6x."
        )
    else:
        print("\nCONCLUSION: System remains bit-perfect deterministic.")


if __name__ == "__main__":
    asyncio.run(full_cycle())

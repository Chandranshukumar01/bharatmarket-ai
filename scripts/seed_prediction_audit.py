import asyncio
import os
import sys

# Ensure apps is in path
sys.path.append(os.path.abspath("apps"))


async def seed_audit_logs():
    from apps.backend.domain.prediction.audit import get_audit_store
    from apps.backend.domain.prediction.orchestrator import orchestrate_festival_prediction

    print("Seeding Prediction Audit Logs...")

    scenarios = [
        {"city": "mumbai", "festival": "diwali", "business_type": "retail", "sales": 1200.0},
        {"city": "delhi", "festival": "holi", "business_type": "electronics", "sales": 800.0},
        {
            "city": "bangalore",
            "festival": "ganesh_chaturthi",
            "business_type": "fmcg",
            "sales": 2500.0,
        },
    ]

    for s in scenarios:
        try:
            print(f"Running prediction for {s['city']} / {s['festival']}...")
            await orchestrate_festival_prediction(
                city=s["city"],
                festival=s["festival"],
                business_type=s["business_type"],
                historical_avg_daily_sales=s["sales"],
            )
        except Exception as e:
            print(f"Prediction failed for {s['city']}: {e}")

    logs = get_audit_store().get_logs()
    print(f"Successfully seeded {len(logs)} audit log entries.")


if __name__ == "__main__":
    asyncio.run(seed_audit_logs())

import asyncio
import os
import sys
import random

# Ensure apps is in path
sys.path.append(os.path.abspath("apps"))

async def simulate_usage():
    from apps.backend.domain.prediction.orchestrator import orchestrate_festival_prediction
    from apps.backend.domain.prediction.audit import get_audit_store
    
    print("Simulating 20 Real Usage Scenarios...")
    get_audit_store().clear()
    
    cities = ["mumbai", "delhi", "bangalore", "chennai", "kolkata"]
    festivals = ["diwali", "holi", "ganesh_chaturthi", "eid", "christmas"]
    business_types = ["retail", "electronics", "fmcg", "fashion"]
    
    for i in range(20):
        city = random.choice(cities)
        fest = random.choice(festivals)
        biz = random.choice(business_types)
        sales = random.uniform(500.0, 5000.0)
        
        try:
            print(f"[{i+1}/20] Run: {city} | {fest} | {biz}")
            await orchestrate_festival_prediction(
                city=city,
                festival=fest,
                business_type=biz,
                historical_avg_daily_sales=sales
            )
        except Exception as e:
            print(f"Failed: {e}")
            
    print(f"✅ Generated {len(get_audit_store().get_logs())} entries for drift analysis.")

if __name__ == "__main__":
    asyncio.run(simulate_usage())

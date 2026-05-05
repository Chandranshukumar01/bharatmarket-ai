import asyncio
import os
import sys
import random
from datetime import datetime, UTC

# Ensure apps is in path
sys.path.append(os.path.abspath("apps"))

def populate_fakes():
    from apps.backend.domain.prediction.audit import get_audit_store
    
    print("Populating Audit Log with 20 deterministic fake entries...")
    store = get_audit_store()
    store.clear()
    
    cities = ["mumbai", "delhi", "bangalore", "chennai", "kolkata"]
    festivals = ["diwali", "holi", "ganesh_chaturthi", "eid", "christmas"]
    business_types = ["retail", "electronics", "fmcg", "fashion"]
    
    for i in range(20):
        city = random.choice(cities)
        fest = random.choice(festivals)
        biz = random.choice(business_types)
        sales = random.uniform(500.0, 5000.0)
        
        # Simulate a prediction result
        predicted_sales = sales * random.uniform(1.1, 2.0)
        result = {
            "prediction": {"predicted_sales": predicted_sales},
            "confidence": random.uniform(0.7, 0.95),
            "cached_fallback": random.choice([True, False])
        }
        
        # Simulate an explanation
        explanation = {
            "primary_driver": "Festival Multiplier" if not result["cached_fallback"] else "Historical Cached Pattern",
            "data_lineage": "Computed via PredictionService" if not result["cached_fallback"] else "Retrieved from SemanticCache"
        }
        
        inputs = {
            "city": city,
            "festival": fest,
            "business_type": biz,
            "historical_avg_daily_sales": sales
        }
        
        store.record_prediction(inputs, result, explanation)
        
    print(f"Successfully populated {len(store.get_logs())} entries.")

if __name__ == "__main__":
    populate_fakes()

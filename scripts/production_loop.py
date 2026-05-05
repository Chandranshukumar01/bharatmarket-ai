import asyncio
import os
import sys

# Ensure apps is in path
sys.path.append(os.path.abspath("apps"))

async def run_production_loop():
    from apps.backend.core_loop.engine import engine
    from apps.backend.core_loop.store import store
    from apps.backend.core_loop.evaluate import evaluator
    
    print("--- BHARATMARKET AI: PRODUCTION LOOP ---")
    
    # 1. PREDICT
    baseline = 100
    prediction = await engine.predict_inventory(baseline)
    print(f"Engine: Predicted {prediction} units (Baseline: {baseline})")
    
    # 2. OUTCOME (Simulated Reality)
    actual = 175
    store.record("DECISION_001", actual)
    print(f"Store: Recorded Actual Sales: {actual}")
    
    # 3. EVALUATE
    improvement = evaluator.compare(prediction, actual, baseline)
    print(f"Evaluator: Outcome vs Baseline: {improvement:+.2%}")
    
    print("\nVERDICT: " + ("SUCCESS" if improvement > 0 else "NO_IMPROVEMENT"))

if __name__ == "__main__":
    asyncio.run(run_production_loop())

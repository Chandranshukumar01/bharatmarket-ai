import os
import json
import jsonlines
import numpy as np
from sklearn.linear_model import LinearRegression

# The Offline Trainer. Run this via a CronJob or manual script 
# to digest the output of the RL agent and calculate formal mathematical predictions.
# This keeps `scikit-learn` entirely OUT of the production runtime container.

LOG_FILE = "../ai-optimizer/data/decisions.jsonl"
WEIGHTS_FILE = "../ai-optimizer/weights.json"

def train():
    if not os.path.exists(LOG_FILE):
        print(f"Audit log {LOG_FILE} not found. Ensure agent has run and collected data.")
        # For demonstration, generate synthetic dummy weights if log missing
        dummy_weights = {
            "coef": [150.0, -25.0, 0.45], # High CPU causes latency, more replicas reduces it, high rps increases it
            "intercept": 50.0
        }
        with open(WEIGHTS_FILE, 'w') as f:
            json.dump(dummy_weights, f)
        print("Generated initial synthetic boundary weights.")
        return

    X = []
    y = []

    print("Parsing audit logs...")
    with jsonlines.open(LOG_FILE) as reader:
        for obj in reader:
            state = obj.get("state", {})
            cpu_util = state.get("cpu_util_pct")
            replicas = state.get("replicas")
            rps = state.get("rps")
            latency = state.get("latency_p95")

            if None in (cpu_util, replicas, rps, latency):
                continue
            
            # Predict latency as f(cpu, replicas, rps)
            X.append([cpu_util, replicas, rps])
            y.append(latency)

    if len(X) < 10:
        print("Not enough data points yet. Predictor requires at least 10 observations.")
        return

    print(f"Training OLS Linear Regression on {len(X)} tuples...")
    model = LinearRegression()
    model.fit(X, y)

    coef_list = model.coef_.tolist()
    intercept = float(model.intercept_)

    weights = {
        "coef": coef_list,
        "intercept": intercept
    }

    with open(WEIGHTS_FILE, 'w') as f:
         json.dump(weights, f)
         
    print(f"SUCCESS: Exported Runtime Matrix -> {WEIGHTS_FILE}")
    print(f"Matrix: β_cpu={coef_list[0]:.2f}, β_rep={coef_list[1]:.2f}, β_rps={coef_list[2]:.2f}, β0={intercept:.2f}")

if __name__ == "__main__":
    train()

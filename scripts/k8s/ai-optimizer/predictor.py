import os
import json
import logging
from collections import deque

logger = logging.getLogger("Optimizer.Predictor")

class LatencyPredictor:
    def __init__(self, weights_path: str = "/app/weights.json"):
        self.weights_path = weights_path
        # Order: [cpu_util_pct, replicas, rps]
        self.coef = [0.0, 0.0, 0.0]
        self.intercept = 0.0
        self.enabled = False
        
        # Confidence tracking
        self.error_history = deque(maxlen=10)
        self.load_weights()

    def load_weights(self):
        if os.path.exists(self.weights_path):
            try:
                with open(self.weights_path, 'r') as f:
                    data = json.load(f)
                    self.coef = data.get("coef", [0.0, 0.0, 0.0])
                    self.intercept = data.get("intercept", 0.0)
                    self.enabled = True
                logger.info(f"Loaded Linear Regression weights: coef={self.coef}, intercept={self.intercept:.2f}")
            except Exception as e:
                logger.error(f"Failed to load predictor weights: {e}")
                self.enabled = False
        else:
            logger.warning(f"Weights file not found at {self.weights_path}. Predictor will remain DISABLED until offline training completes.")

    def predict(self, cpu_util_pct: float, replicas: float, rps: float) -> float:
        if not self.enabled:
            return 0.0
        return max(0.0, (
            self.coef[0] * cpu_util_pct +
            self.coef[1] * replicas +
            self.coef[2] * rps +
            self.intercept
        ))

    def evaluate_confidence(self, actual_latency: float, predicted_latency: float):
        if not self.enabled: return
        error = abs(actual_latency - predicted_latency)
        self.error_history.append(error)
        
        if len(self.error_history) >= 5:
            mae = sum(self.error_history) / len(self.error_history)
            if mae > 150.0:  # 150ms drift tolerance threshold
                logger.warning(f"Predictor MAE ({mae:.1f}ms) exceeded 150ms safety threshold! Regression matrix has hallucinated. Tripping Confidence Gate.")
                self.enabled = False
                self.error_history.clear()

    def simulate_action(self, action: str, current_cpu_pct: float, current_replicas: float, forecast_rps: float) -> float:
        """Runs an architectural simulation to predict future state if action is taken."""
        new_cpu_util = current_cpu_pct
        new_replicas = current_replicas
        
        if action == "scale_up_1":
            # Adding a replica reduces the overall RPS pressure per pod
            new_replicas += 1.0
        elif action == "increase_cpu_20pct":
            # Expanding limits mathematically dilutes the utilization percentage
            new_cpu_util = max(0.1, current_cpu_pct * 0.8)
            
        return self.predict(new_cpu_util, new_replicas, forecast_rps)

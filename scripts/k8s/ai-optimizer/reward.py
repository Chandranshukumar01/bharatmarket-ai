"""
BharatMarket AI Optimizer — Reward Function
=============================================
Calculates the Multi-Objective Reward based on SLO adherence, efficiency,
and resource costs. This defines the "goal" for the Reinforcement Learning agent.
"""

import logging
from typing import Dict
from config import SLOConfig, RewardWeights

logger = logging.getLogger("Optimizer.Reward")

class RewardCalculator:
    def __init__(self, slo: SLOConfig, weights: RewardWeights):
        self.slo = slo
        self.w = weights
        
    def calculate(self, state: Dict[str, float]) -> float:
        """
        Calculate scalar reward based on the unified SLO model.
        Positive values reinforce behavior, negative values penalize.
        """
        # 1. Latency Penalty
        # If below SLO, penalty is 0. If above, scales quadratically to strongly penalize massive spikes.
        excess_latency = max(0.0, state["latency_p95"] - self.slo.latency_p95_ms)
        latency_penalty = (excess_latency / self.slo.latency_p95_ms) ** 2
        
        # 2. Error Rate Penalty
        # Errors are deadly. Exceeding SLO immediately triggers massive penalty.
        excess_errors = max(0.0, state["error_rate"] - self.slo.error_rate_max)
        error_penalty = (excess_errors / 0.01) * 10.0  # e.g., 1% above SLO = 10 points
        
        # 3. CPU Throttling Penalty
        # Throttling directly impacts performance predictability
        throttle_penalty = state["cpu_throttling_pct"] * 5.0
        
        # 4. OOM Penalty
        # Catastrophic failure
        oom_penalty = 50.0 if state["oom_kills_5m"] > 0 else 0.0
        
        # 5. Utilization Efficiency Reward
        # Reward finding the "sweet spot" of CPU utilization (e.g. 70-85%)
        # Over-provisioning (low util) = 0 reward. Under-provisioning (near 100%) is dangerous.
        util = state["cpu_util_pct"]
        if 0.60 <= util <= 0.85:
            efficiency_reward = util  # Highest reward for perfect utilization
        elif util < 0.60:
            efficiency_reward = util * 0.5  # Wasting resources is penalized implicitly
        else:
            efficiency_reward = -util # Danger zone
            
        # 6. Resource Cost Penalty
        # Penalize having high limits/requests when traffic doesn't demand it
        # Roughly normalize cost as a factor of replicas and CPU requests
        normalized_cost = (state["replicas"] * state["cpu_request_m"]) / 1000.0
        cost_penalty = normalized_cost * 0.1
        
        # Total Weighted Reward
        reward = (
            - (self.w.w_latency * latency_penalty)
            - (self.w.w_error * error_penalty)
            - (self.w.w_throttle * throttle_penalty)
            - oom_penalty
            + (self.w.w_utilization * efficiency_reward)
            - (self.w.w_cost * cost_penalty)
        )
        
        logger.debug(f"Reward calculation breakdown: "
                     f"Lat Penalty=-{self.w.w_latency*latency_penalty:.2f}, "
                     f"Err Penalty=-{self.w.w_error*error_penalty:.2f}, "
                     f"Thr Penalty=-{self.w.w_throttle*throttle_penalty:.2f}, "
                     f"OOM Penalty=-{oom_penalty:.2f}, "
                     f"Eff Reward=+{self.w.w_utilization*efficiency_reward:.2f}, "
                     f"Cost Penalty=-{self.w.w_cost*cost_penalty:.2f} "
                     f"-> TOTAL = {reward:.2f}")
                     
        return reward

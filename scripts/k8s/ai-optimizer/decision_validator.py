"""
BharatMarket AI Optimizer — Decision Validator
================================================
Critical Safety Layer. Intercepts the RL agent's intended action
and vetoes it if it violates hard system boundaries.
"""

import logging
from typing import Dict
from config import TargetConfig, SafetyConfig

logger = logging.getLogger("Optimizer.Validator")

class DecisionValidator:
    def __init__(self, target_config: TargetConfig, safety_config: SafetyConfig):
        self.target = target_config
        self.safety = safety_config

    def validate_action(self, action: str, state: Dict[str, float]) -> bool:
        """
        Returns True if the action is SAFE to execute.
        Returns False if the action VOIDED the safety policies.
        """
        logger.debug(f"Validating action '{action}' against current state.")
        
        # 1. No-Op is always safe
        if action == "noop":
            return True
            
        # 2. Scale-Down Safety Violations
        if action == "scale_down_1":
            if state["replicas"] <= self.safety.absolute_min_replicas:
                logger.warning(f"VETOED (scale_down_1): At absolute min replicas ({state['replicas']}).")
                return False
            # Never scale down if the system is currently struggling
            if state["latency_p95"] > self.safety.no_scaledown_latency_ms:
                logger.warning(f"VETOED (scale_down_1): Latency ({state['latency_p95']:.1f}ms) > safe limit ({self.safety.no_scaledown_latency_ms}ms).")
                return False
            if state["error_rate"] > self.safety.no_scaledown_error_rate:
                logger.warning(f"VETOED (scale_down_1): Error rate ({state['error_rate']*100:.2f}%) > safe limit.")
                return False
                
        # 3. Scale-Up Safety Violations
        if action == "scale_up_1":
            if state["replicas"] >= self.target.max_replicas:
                logger.warning(f"VETOED (scale_up_1): At max replicas ({self.target.max_replicas}).")
                return False
                
        # 4. Resource Request Bounds (CPU)
        if action == "decrease_cpu_10pct":
            # Rough approximation to check if decreasing would violate min bounds
            new_cpu = state["cpu_request_m"] * 0.9
            if new_cpu < self.target.min_cpu_request_m:
                logger.warning(f"VETOED (decrease_cpu_10pct): Drops below min limit ({self.target.min_cpu_request_m}m).")
                return False
        if action == "increase_cpu_20pct":
            new_cpu = state["cpu_request_m"] * 1.2
            if new_cpu > self.target.max_cpu_request_m:
                 logger.warning(f"VETOED (increase_cpu_20pct): Exceeds max limit ({self.target.max_cpu_request_m}m).")
                 return False

        # 5. Resource Request Bounds (Memory)
        if action == "decrease_memory_10pct":
            new_mem = state["memory_request_mi"] * 0.9
            if new_mem < self.target.min_memory_request_mi:
                logger.warning(f"VETOED (decrease_memory_10pct): Drops below min limit ({self.target.min_memory_request_mi}Mi).")
                return False
        if action == "increase_memory_20pct":
            new_mem = state["memory_request_mi"] * 1.2
            if new_mem > self.target.max_memory_request_mi:
                 logger.warning(f"VETOED (increase_memory_20pct): Exceeds max limit ({self.target.max_memory_request_mi}Mi).")
                 return False

        # 6. Resource Limits Violations
        if "increase_cpu_limit" in action:
            new_cpu_lim = state["cpu_limit_m"] * 1.2
            if new_cpu_lim > self.target.max_cpu_limit_m:
                logger.warning(f"VETOED (increase_cpu_limit): Exceeds max limit ({self.target.max_cpu_limit_m}m).")
                return False

        if "increase_memory_limit" in action:
            new_mem_lim = state["memory_limit_mi"] * 1.2
            if new_mem_lim > self.target.max_memory_limit_mi:
                logger.warning(f"VETOED (increase_memory_limit): Exceeds max limit ({self.target.max_memory_limit_mi}Mi).")
                return False

        # 7. SRE Change Budgets
        # Max scale step = 1
        if action in ["scale_down_1", "scale_up_1"]:
             logger.debug("VALIDATED: Action respects max_scale_step=1 budget.")
             
        # Max CPU change = 30%
        if "cpu" in action:
             # Our discrete actions are 10% or 20%. Both satisfy the 30% hard limit.
             logger.debug("VALIDATED: Action respects max_cpu_change=30% budget.")

        logger.info(f"Action '{action}' is VALIDATED and safe to apply.")
        return True

"""
BharatMarket AI Optimizer — Main Orchestration Loop
======================================================
Tier-1 ML-driven autoscaling controller. Ties all layers (Rules, Stats, ML) 
together in an endless control loop that runs continuously.
"""

import sys
import time
import json
import logging
import traceback
from datetime import datetime

# Import custom core modules
from config import OptimizerConfig
from kube_client import KubeClient
from metrics_collector import MetricsCollector
from state_builder import StateBuilder
from reward import RewardCalculator
from forecaster import TrafficForecaster
from decision_validator import DecisionValidator
from rl_agent import QLearningAgent
from predictor import LatencyPredictor

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] [%(name)s] %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("Optimizer.Engine")

class AIControlLoop:
    def __init__(self):
        logger.info("Initializing BharatMarket AI Optimization Engine v2...")
        self.config = OptimizerConfig.from_env()
        
        # Override log level if specified
        logger.setLevel(self.config.log.level)
        for h in logging.getLogger().handlers:
            h.setLevel(self.config.log.level)

        # Initialize components
        self.kube = KubeClient(self.config.target)
        # Try local first for dev, fallback to cluster URL
        prom_url = self.config.prometheus.local_url if "localhost" in self.config.prometheus.local_url else self.config.prometheus.url
        self.metrics = MetricsCollector(prom_url, self.config.prometheus.query_timeout_seconds)
        
        self.reward_calc = RewardCalculator(self.config.slo, self.config.rewards)
        self.forecaster = TrafficForecaster(self.config.forecast)
        self.validator = DecisionValidator(self.config.target, self.config.safety)
        self.agent = QLearningAgent(self.config.rl, self.config.actions)
        self.state_builder = StateBuilder(window_size=3)
        self.predictor = LatencyPredictor()
        
        # State memory for ML Bellman equation
        self.previous_state = None
        self.previous_action = None
        self.last_action_timestamp = 0.0

    def execute_action(self, action: str, state: dict) -> bool:
        """Translates abstract RL action into concrete Kubernetes API patches."""
        
        curr_rep = state["replicas"]
        curr_cpu_req = state["cpu_request_m"]
        curr_cpu_lim = state["cpu_limit_m"]
        curr_mem_req = state["memory_request_mi"]
        curr_mem_lim = state["memory_limit_mi"]
        
        patch_kwargs = {}
        
        if action == "scale_up_1":
            patch_kwargs["replicas"] = int(curr_rep) + 1
        elif action == "scale_down_1":
            patch_kwargs["replicas"] = int(curr_rep) - 1
            
        elif action == "increase_cpu_20pct":
            patch_kwargs["cpu_request"] = f"{int(curr_cpu_req * 1.2)}m"
        elif action == "decrease_cpu_10pct":
            patch_kwargs["cpu_request"] = f"{int(curr_cpu_req * 0.9)}m"
            
        elif action == "increase_memory_20pct":
            patch_kwargs["memory_request"] = f"{int(curr_mem_req * 1.2)}Mi"
        elif action == "decrease_memory_10pct":
            patch_kwargs["memory_request"] = f"{int(curr_mem_req * 0.9)}Mi"
            
        elif action == "increase_cpu_limit_20pct":
            patch_kwargs["cpu_limit"] = f"{int(curr_cpu_lim * 1.2)}m"
        elif action == "increase_memory_limit_20pct":
            patch_kwargs["memory_limit"] = f"{int(curr_mem_lim * 1.2)}Mi"

        if patch_kwargs and self.config.mode == "active":
            return self.kube.patch_deployment(**patch_kwargs)
            
        if self.config.mode == "observe":
            logger.info(f"[DRY-RUN] Would have patched with: {patch_kwargs}")
            return True
            
        return False

    def log_decision(self, state, action, reward, is_vetoed, is_spike):
        """Audit trail for MLOps tracking."""
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "mode": self.config.mode,
            "state": state,
            "action_proposed": action,
            "reward": reward,
            "vetoed": is_vetoed,
            "spike_predicted": is_spike
        }
        
        # In a real environment, we'd append to a JSONL file mounted via PV
        try:
            import os
            os.makedirs(os.path.dirname(self.config.log.decision_log_path), exist_ok=True)
            with open(self.config.log.decision_log_path, 'a') as f:
                f.write(json.dumps(log_entry) + '\n')
        except Exception as e:
            logger.debug(f"Could not persist decision log: {e}")

    def run_cycle(self):
        """The core AI Control Loop step."""
        logger.info("-" * 60)
        logger.info(f"AI Optimization Cycle Started - Mode: {self.config.mode.upper()}")
        
        # 1. Gather Data (Sense)
        try:
            k8s_state = self.kube.get_deployment_state()
            raw_metrics = self.metrics.get_current_metrics(
                self.config.target.namespace, 
                self.config.target.container_name
            )
        except Exception as e:
            logger.error(f"Failed to gather sensory data: {e}")
            return

        # 2. Build Internal Representation (Perceive)
        current_state = self.state_builder.build_state(k8s_state, raw_metrics)
        
        # 3. Time Series Forecasting (Pattern detection)
        # Feed traffic to forecaster
        self.forecaster.add_data_point(current_state["rps"])
        spike_predicted = self.forecaster.predict_spike()
        
        # 4. Learning Phase (True SRE Credit Assignment)
        # We enforce a Reward Delay. The AI must wait for K8s pod spin-up
        # and Prometheus aggregation intervals before attributing reward to an action.
        
        current_reward = self.reward_calc.calculate(current_state)
        time_since_last_action = datetime.now().timestamp() - self.last_action_timestamp
        in_cooldown = time_since_last_action < 120.0
        
        if self.previous_state and self.previous_action and not in_cooldown:
            logger.info(f"Evaluating previous action '{self.previous_action}'. State stabilized. Reward acquired: {current_reward:.2f}")
            self.agent.learn(
                old_state_dict=self.previous_state,
                action=self.previous_action,
                reward=current_reward,
                new_state_dict=current_state
            )
            # Clear previous to prevent overlapping learning traces for the same event
            self.previous_action = None
        
        # 4.5. Model-Based Prediction Confidence Update
        predicted_now = self.predictor.predict(current_state["cpu_util_pct"], current_state["replicas"], current_state["rps"])
        if self.predictor.enabled:
            self.predictor.evaluate_confidence(current_state["latency_p95"], predicted_now)
            
        forecast_rps = self.forecaster.get_forecast(steps_ahead=5)
        
        # 5. Fast Reactor (Rule-Based overrides)
        action_to_take = None
        
        if current_state["oom_kills_5m"] > 0:
            logger.error("🚨 CRISIS: OOMKilled detected! Forcing memory limit increase via Fast Reactor.")
            action_to_take = "increase_memory_limit_20pct"
            in_cooldown = False # Bypass cooldown for emergency survival
            
        elif spike_predicted:
            logger.warning("🚨 PREDICTION: Traffic Spike incoming! Pre-emptive scale up via Layer 2.")
            action_to_take = "scale_up_1"
            
        elif self.predictor.enabled and not in_cooldown:
            future_latency = self.predictor.predict(current_state["cpu_util_pct"], current_state["replicas"], forecast_rps)
            if future_latency > self.config.slo.max_latency_ms:
                logger.warning(f"🚨 PROACTIVE MODEL: Linear Predictor foresees {future_latency:.0f}ms latency violation!")
                # Simulate override sandbox
                sim_scale_lat = self.predictor.simulate_action('scale_up_1', current_state["cpu_util_pct"], current_state["replicas"], forecast_rps)
                if sim_scale_lat < self.config.slo.max_latency_ms:
                     logger.info(f"✔ Simulation verified: 'scale_up_1' averts crisis (drops future latency to {sim_scale_lat:.0f}ms). Intercepting RL.")
                     action_to_take = "scale_up_1"
                else:
                     logger.info("Simulation determined scale_up_1 insufficient. Defaulting to CPU limit expansion.")
                     action_to_take = "increase_cpu_20pct"
            else:
                 # No predicted violation. RL is allowed to optimize freely.
                 action_to_take = self.agent.get_action(current_state)
                 
        else:
            # 6. RL Engine Decision (Trial & Error Layer if Model Off)
            action_to_take = self.agent.get_action(current_state)
            
        # Post-decision Cooldown Governor
        if in_cooldown and action_to_take != "noop":
            logger.info(f"Agent in COOLDOWN ({120-time_since_last_action:.0f}s left). Action '{action_to_take}' suppressed to 'noop'.")
            action_to_take = "noop"
            
        # 7. Safety Enforcement (Validator)
        is_safe = self.validator.validate_action(action_to_take, current_state)
        
        # 8. Actuate (Act)
        if is_safe and action_to_take != "noop":
            success = self.execute_action(action_to_take, current_state)
            if success:
                logger.info(f"✔ Action '{action_to_take}' executed successfully within 20% Change Budget limits.")
                self.last_action_timestamp = datetime.now().timestamp()
            else:
                logger.warning(f"✘ Action '{action_to_take}' execution failed.")
        elif not is_safe:
               logger.warning(f"✘ Action '{action_to_take}' VETOED by safety constraints.")
               action_to_take = "noop" # Force learning that this was a dead end
               
        # 9. Audit & Memory
        self.log_decision(current_state, action_to_take, current_reward, not is_safe, spike_predicted)
        
        self.previous_state = current_state
        self.previous_action = action_to_take
        logger.info(f"Cycle completed. Agent epsilon: {self.agent.epsilon:.3f}")

    def start(self):
        """Entrypoint for continuous execution."""
        logger.info(f"Engine starting in continuous loop (Interval: {self.config.loop_interval_seconds}s)")
        while True:
            try:
                self.run_cycle()
            except KeyboardInterrupt:
                logger.info("Engine halted by operator.")
                sys.exit(0)
            except Exception as e:
                logger.error(f"Unrecoverable error in control loop: {e}")
                traceback.print_exc()
            
            # Sleep until next cycle
            logger.debug(f"Sleeping for {self.config.loop_interval_seconds}s...")
            time.sleep(self.config.loop_interval_seconds)

if __name__ == "__main__":
    engine = AIControlLoop()
    engine.start()

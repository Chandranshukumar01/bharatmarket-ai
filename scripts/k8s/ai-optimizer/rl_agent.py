"""
BharatMarket AI Optimizer — Reinforcement Learning Agent (Q-Learning)
========================================================================
Implements a Q-Learning agent with epsilon-greedy exploration.
Discretizes continuous metrics into "buckets" to forms states, maps these to
the discrete ActionSpace, and iteratively learns optimal resource provisioning.
"""

import json
import logging
import random
import os
import math
from typing import Dict, Any, Tuple
from config import RLConfig, ActionSpace

logger = logging.getLogger("Optimizer.RLAgent")

class QLearningAgent:
    def __init__(self, rl_config: RLConfig, action_space: ActionSpace):
        self.config = rl_config
        self.actions = action_space
        self.q_table = {}
        self.epsilon = self.config.epsilon_start
        self.episodes = 0
        
        # Continuous dimension boundaries for state discretization
        # e.g.: cpu_util 0.0 -> 1.0 binned into 5 buckets
        self.bins = self.config.state_bins
        
        self.load_model()

    def discretize_state(self, state: Dict[str, float]) -> str:
        """
        Converts continuous K8s metrics into a discrete string state representation.
        We group key continuous metrics into discrete buckets to limit the Q-table size.
        """
        # Bucket: CPU utilization (0-100% -> 5 bins)
        cpu_bin = min(self.bins - 1, math.floor(state.get("cpu_util_pct", 0.0) * self.bins))
        # Bucket: Memory utilization
        mem_bin = min(self.bins - 1, math.floor(state.get("memory_util_pct", 0.0) * self.bins))
        # Bucket: RPS (Low, Med, High, Extreme)
        rps = state.get("rps", 0.0)
        rps_bin = 0 if rps < 100 else 1 if rps < 500 else 2 if rps < 1000 else 3
        # Bucket: Replicas (exact integer)
        rep_bin = int(state.get("replicas", 1))
        # Bucket: Error state (Binary: Failing or Healthy)
        err_bin = 1 if state.get("error_rate", 0.0) > 0.005 else 0
        
        state_key = f"{cpu_bin}_{mem_bin}_{rps_bin}_{rep_bin}_{err_bin}"
        return state_key

    def get_action(self, state_dict: Dict[str, float]) -> str:
        """
        Epsilon-greedy policy for action selection.
        With probability epsilon, explore (random action).
        Otherwise, exploit (choose best known action for current state).
        """
        state_key = self.discretize_state(state_dict)
        
        # Ensure state exists in Q-table
        if state_key not in self.q_table:
            # Initialize all actions for this state to 0.0
            self.q_table[state_key] = {a: 0.0 for a in self.actions.actions}
            
        # Exploration vs Exploitation
        if random.random() < self.epsilon:
            action = random.choice(self.actions.actions)
            logger.info(f"RL [EXPLORE]: Selected random action '{action}' (epsilon={self.epsilon:.3f})")
        else:
            # Exploit best action
            actions_dict = self.q_table[state_key]
            # Get action with highest Q value
            action = max(actions_dict, key=actions_dict.get)
            q_val = actions_dict[action]
            logger.info(f"RL [EXPLOIT]: Selected optimal action '{action}' (Q-Value={q_val:.2f})")
            
        return action

    def learn(self, old_state_dict: Dict[str, float], action: str, reward: float, new_state_dict: Dict[str, float]):
        """
        Q-Learning Update Rule (Bellman Equation)
        Q(s,a) = Q(s,a) + alpha * [Reward + gamma * max Q(s',a') - Q(s,a)]
        """
        state = self.discretize_state(old_state_dict)
        new_state = self.discretize_state(new_state_dict)
        
        # Initialize if unvisited
        if state not in self.q_table:
             self.q_table[state] = {a: 0.0 for a in self.actions.actions}
        if new_state not in self.q_table:
             self.q_table[new_state] = {a: 0.0 for a in self.actions.actions}
             
        # Find maximum future reward
        max_future_q = max(self.q_table[new_state].values())
        current_q = self.q_table[state][action]
        
        # Core Formula
        new_q = current_q + self.config.learning_rate * (reward + self.config.discount_factor * max_future_q - current_q)
        
        # Update Table
        self.q_table[state][action] = new_q
        logger.debug(f"RL State Update: Q({state}, {action}) updated {current_q:.3f} -> {new_q:.3f}")
        
        self.episodes += 1
        phase = self.update_phase()
        
        # Persist Memory
        if self.episodes % 5 == 0:
            self.save_model()
            logger.info(f"RL Agent is in Phase: {phase} (Episode: {self.episodes}, Epsilon: {self.epsilon:.3f})")

    def update_phase(self) -> str:
        """Govern the agent's behavior based on training maturity."""
        if self.episodes <= 50:
            # Phase 1: Explore (Random actions to discover boundaries)
            self.epsilon = 1.0
            return "EXPLORE"
        elif self.episodes <= 200:
            # Phase 2: Hybrid (Decay from 1.0 down to 0.1 over 150 eps)
            progress = (self.episodes - 50) / 150.0
            self.epsilon = max(self.config.epsilon_min, 1.0 - (0.9 * progress))
            return "HYBRID"
        else:
            # Phase 3: Exploit (Strictly follow optimal policy, 5% random for drift)
            self.epsilon = self.config.epsilon_min
            return "EXPLOIT"

    def load_model(self):
        """Loads historical Q-table memory from persistent volume."""
        if os.path.exists(self.config.q_table_path):
            try:
                with open(self.config.q_table_path, 'r') as f:
                    data = json.load(f)
                    self.q_table = data.get("q_table", {})
                    self.episodes = data.get("episodes", 0)
                    self.update_phase()
                logger.info(f"Loaded ML model brain from '{self.config.q_table_path}'. Resumed at episode {self.episodes}.")
            except Exception as e:
                logger.error(f"Failed to load ML model: {e}")
                self.q_table = {}

    def save_model(self):
        """Saves current state to persistent volume ensuring continuous learning."""
        try:
            # Ensure path exists
            os.makedirs(os.path.dirname(self.config.q_table_path), exist_ok=True)
            with open(self.config.q_table_path, 'w') as f:
                json.dump({
                    "episodes": self.episodes,
                    "epsilon": self.epsilon,
                    "q_table": self.q_table
                }, f, indent=2)
            logger.debug(f"Saved ML model brain to disk.")
        except Exception as e:
            logger.error(f"Failed to save ML model: {e}")

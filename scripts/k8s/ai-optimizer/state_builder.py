"""
BharatMarket AI Optimizer — State Builder
=============================================
Combines raw K8s API data and Prometheus metrics into the formal,
quantified State representation required by the Reinforcement Learning agent.
"""

import logging
import statistics
from collections import deque
from typing import Dict, Any
from kube_client import parse_k8s_cpu, parse_k8s_memory

logger = logging.getLogger("Optimizer.StateBuilder")

class StateBuilder:
    def __init__(self, window_size: int = 3):
        self.latency_history = deque(maxlen=window_size)
        self.cpu_history = deque(maxlen=window_size)

    def build_state(self, deployment_state: Dict[str, Any], metrics: Dict[str, float]) -> Dict[str, float]:
        """
        Constructs the formal RL State vector.
        Transforms raw values into ratios and percentages useful for ML.
        """
        # Parse K8s string limits into numeric values
        cpu_req_m = parse_k8s_cpu(deployment_state.get("cpu_request", "0m"))
        mem_req_mi = parse_k8s_memory(deployment_state.get("memory_request", "0Mi"))
        
        cpu_lim_m = parse_k8s_cpu(deployment_state.get("cpu_limit", "0m"))
        mem_lim_mi = parse_k8s_memory(deployment_state.get("memory_limit", "0Mi"))
        
        replicas = deployment_state.get("replicas", 1)
        
        # ---------------------------------------------------------
        # Critical State Dervations (Converting absolutes to ratios)
        # ---------------------------------------------------------
        
        # 1. CPU Utilization (%)
        # Metrics return CPU usage in 'cores' (seconds/second).
        # We need to compare it against the *limit* to see how close to throttling we are.
        cpu_usage_cores = metrics.get("cpu_util_cores", 0.0)
        cpu_limit_cores = cpu_lim_m / 1000.0 if cpu_lim_m > 0 else 1.0 # Avoid div/0
        
        # Multiplied by replicas because CPU usage from prom is aggregate across all pods in the deployment
        aggregate_cpu_limit = cpu_limit_cores * replicas
        cpu_util_pct = (cpu_usage_cores / aggregate_cpu_limit) if aggregate_cpu_limit > 0 else 0.0
        
        # Apply metric smoothing for Noise Reduction
        self.cpu_history.append(min(1.0, cpu_util_pct))
        self.latency_history.append(metrics.get("latency_p95", 0.0))
        
        smoothed_cpu_pct = statistics.mean(self.cpu_history)
        smoothed_latency_p95 = statistics.mean(self.latency_history)
        logger.debug(f"Metric Smoothing Active (Window=3): CPU {smoothed_cpu_pct*100:.1f}%, Latency {smoothed_latency_p95:.1f}ms")
        
        # 2. Memory Utilization (%)
        mem_usage_mi = metrics.get("memory_util_mi", 0.0)
        aggregate_mem_limit = mem_lim_mi * replicas
        mem_util_pct = (mem_usage_mi / aggregate_mem_limit) if aggregate_mem_limit > 0 else 0.0
        
        # Formal State Dict
        state = {
            # Application Performance Attributes
            "rps": metrics.get("rps", 0.0),
            "latency_p95": smoothed_latency_p95,
            "error_rate": metrics.get("error_rate", 0.0),
            
            # Resource Health Attributes
            "cpu_util_pct": smoothed_cpu_pct,          # Smoothed
            "memory_util_pct": min(1.0, mem_util_pct),       # Cap at 100%
            "cpu_throttling_pct": metrics.get("cpu_throttling_pct", 0.0),
            "oom_kills_5m": metrics.get("oom_kills_5m", 0.0),
            
            # Current Provisioning Attributes
            "replicas": float(replicas),
            "cpu_limit_m": float(cpu_lim_m),
            "memory_limit_mi": float(mem_lim_mi),
            "cpu_request_m": float(cpu_req_m),
            "memory_request_mi": float(mem_req_mi)
        }
        
        logger.debug(f"Constructed RL State Vector: {state}")
        return state

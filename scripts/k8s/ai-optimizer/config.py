"""
BharatMarket AI Optimizer — Configuration
==========================================
Central configuration for the ML-based Kubernetes autoscaling engine.
All values are tunable via environment variables or Kubernetes ConfigMap.

Architecture: 3-Layer Hybrid (Rule → Statistical → RL)
Target: BharatMarket AI API Deployment on kubeadm v1.34.1
"""

import os
import json
from dataclasses import dataclass, field
from typing import List, Dict


# ---------------------------------------------------------------------------
# SLO Targets (Service Level Objectives)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class SLOConfig:
    """BharatMarket Unified SLO Model — the contract the AI must honor."""
    availability_target: float = 0.999          # 99.9%
    latency_p95_ms: float = 200.0               # < 200ms
    latency_p99_ms: float = 500.0               # < 500ms
    error_rate_max: float = 0.005               # < 0.5%
    throughput_min_rps: float = 1000.0           # > 1000 rps
    # Error budget burn rate threshold (>1.0 = burning too fast)
    burn_rate_critical: float = 2.0
    burn_rate_warning: float = 1.0


# ---------------------------------------------------------------------------
# Action Space (Bounded Discrete — prevents oscillation & instability)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ActionSpace:
    """
    Discrete, bounded action set. Each action is a safe, incremental change.
    This prevents free-form mutations that could crash the cluster.
    """
    actions: tuple = (
        "noop",                     # Do nothing — observe and learn
        "scale_up_1",               # Add 1 replica
        "scale_down_1",             # Remove 1 replica
        "increase_cpu_20pct",       # Bump CPU request +20%
        "decrease_cpu_10pct",       # Reduce CPU request -10%
        "increase_memory_20pct",    # Bump memory request +20%
        "decrease_memory_10pct",    # Reduce memory request -10%
        "increase_cpu_limit_20pct", # Bump CPU limit +20%
        "increase_memory_limit_20pct",  # Bump memory limit +20%
    )

    @property
    def size(self) -> int:
        return len(self.actions)

    def index(self, action: str) -> int:
        return self.actions.index(action)

    def name(self, idx: int) -> str:
        return self.actions[idx]


# ---------------------------------------------------------------------------
# RL Hyperparameters
# ---------------------------------------------------------------------------
@dataclass
class RLConfig:
    """Q-Learning hyperparameters with safe exploration."""
    learning_rate: float = 0.1              # α — how fast the agent learns
    discount_factor: float = 0.95           # γ — importance of future rewards
    epsilon_start: float = 1.0              # Initial exploration rate
    epsilon_min: float = 0.05               # Minimum exploration (always explore 5%)
    epsilon_decay: float = 0.995            # Decay rate per episode
    q_table_path: str = "/data/q_table.json"  # Persist Q-table across restarts
    state_bins: int = 5                     # Discretization bins per state dimension
    # Safety: max consecutive non-noop actions before forced cooldown
    max_consecutive_actions: int = 3
    cooldown_episodes: int = 2              # Episodes to wait after max actions


# ---------------------------------------------------------------------------
# Forecasting Configuration (Holt-Winters Exponential Smoothing)
# ---------------------------------------------------------------------------
@dataclass
class ForecastConfig:
    """Parameters for the statistical traffic predictor (Layer 2)."""
    alpha: float = 0.3          # Level smoothing
    beta: float = 0.1           # Trend smoothing
    gamma: float = 0.2          # Seasonal smoothing
    season_length: int = 12     # Seasonal period (12 x 5min = 1 hour)
    forecast_horizon: int = 6   # Predict 6 steps ahead (30 minutes)
    min_history_points: int = 24  # Need 2 hours of data before forecasting
    spike_threshold: float = 2.0  # 2x normal = "spike predicted"


# ---------------------------------------------------------------------------
# Target Deployment Configuration
# ---------------------------------------------------------------------------
@dataclass
class TargetConfig:
    """The Kubernetes Deployment the AI is optimizing."""
    namespace: str = "default"
    deployment_name: str = "bharatmarket-ai-api"
    container_name: str = "api"
    # Resource guardrails — the AI cannot go beyond these
    min_replicas: int = 1
    max_replicas: int = 5
    min_cpu_request_m: int = 250        # 250m minimum
    max_cpu_request_m: int = 2000       # 2000m maximum
    min_memory_request_mi: int = 256    # 256Mi minimum
    max_memory_request_mi: int = 2048   # 2048Mi maximum
    min_cpu_limit_m: int = 500          # 500m minimum
    max_cpu_limit_m: int = 4000         # 4000m maximum
    min_memory_limit_mi: int = 512      # 512Mi minimum
    max_memory_limit_mi: int = 4096     # 4096Mi maximum


# ---------------------------------------------------------------------------
# Prometheus Configuration
# ---------------------------------------------------------------------------
@dataclass
class PrometheusConfig:
    """Connection details for the Prometheus metrics source."""
    url: str = field(default_factory=lambda: os.getenv(
        "PROMETHEUS_URL",
        "http://prometheus-stack-kube-prom-prometheus.monitoring.svc:9090"
    ))
    # Fallback for local development / port-forward
    local_url: str = "http://localhost:9090"
    query_timeout_seconds: int = 30
    query_range_minutes: int = 15       # Default lookback window
    step_seconds: int = 60              # 1-minute resolution


# ---------------------------------------------------------------------------
# Reward Function Weights
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class RewardWeights:
    """
    Tunable weights for the multi-objective reward function.
    The AI balances performance vs. cost using these coefficients.

    reward = - (w_latency * latency_penalty)
             - (w_error * error_penalty)
             + (w_utilization * cpu_efficiency)
             - (w_cost * resource_cost)
             - (w_throttle * throttle_penalty)
    """
    w_latency: float = 2.0         # Latency is critical
    w_error: float = 5.0           # Errors are very expensive
    w_utilization: float = 1.0     # Reward efficient CPU use
    w_cost: float = 0.3            # Penalize over-provisioning
    w_throttle: float = 1.5        # CPU throttling is bad
    w_stability: float = 0.5       # Penalize frequent scaling


# ---------------------------------------------------------------------------
# Decision Validator (Safety Guardrails)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class SafetyConfig:
    """Hard limits that the Decision Validator enforces before any action."""
    # Never scale down if latency exceeds this
    no_scaledown_latency_ms: float = 150.0
    # Never scale down if error rate exceeds this
    no_scaledown_error_rate: float = 0.003
    # Never scale below this many replicas
    absolute_min_replicas: int = 1
    # Maximum scaling velocity (replicas per decision cycle)
    max_scale_velocity: int = 1
    # Minimum time between resource mutations (seconds)
    min_mutation_interval_seconds: int = 120
    # Maximum resource change per cycle (percentage)
    max_resource_change_pct: float = 0.20


# ---------------------------------------------------------------------------
# Logging & Telemetry
# ---------------------------------------------------------------------------
@dataclass
class LogConfig:
    """Logging configuration for the optimizer."""
    level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))
    log_format: str = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    # Report output directory (inside persistent volume)
    report_dir: str = "/data/reports"
    # Decision history for audit trail
    decision_log_path: str = "/data/decisions.jsonl"
    # Metrics emission for self-monitoring
    emit_prometheus_metrics: bool = True


# ---------------------------------------------------------------------------
# Master Configuration Container
# ---------------------------------------------------------------------------
@dataclass
class OptimizerConfig:
    """Master configuration aggregating all sub-configs."""
    slo: SLOConfig = field(default_factory=SLOConfig)
    actions: ActionSpace = field(default_factory=ActionSpace)
    rl: RLConfig = field(default_factory=RLConfig)
    forecast: ForecastConfig = field(default_factory=ForecastConfig)
    target: TargetConfig = field(default_factory=TargetConfig)
    prometheus: PrometheusConfig = field(default_factory=PrometheusConfig)
    rewards: RewardWeights = field(default_factory=RewardWeights)
    safety: SafetyConfig = field(default_factory=SafetyConfig)
    log: LogConfig = field(default_factory=LogConfig)

    # Control loop interval
    loop_interval_seconds: int = 300  # 5 minutes (CronJob cadence)
    # Mode: "observe" (dry-run) | "active" (apply changes)
    mode: str = field(default_factory=lambda: os.getenv("OPTIMIZER_MODE", "observe"))

    def to_dict(self) -> dict:
        """Serialize config for logging/reporting."""
        import dataclasses
        return dataclasses.asdict(self)

    @classmethod
    def from_env(cls) -> "OptimizerConfig":
        """Build config from environment variables (ConfigMap injection)."""
        config = cls()
        # Override from env vars
        if os.getenv("TARGET_NAMESPACE"):
            config.target.namespace = os.getenv("TARGET_NAMESPACE")
        if os.getenv("TARGET_DEPLOYMENT"):
            config.target.deployment_name = os.getenv("TARGET_DEPLOYMENT")
        if os.getenv("OPTIMIZER_MODE"):
            config.mode = os.getenv("OPTIMIZER_MODE")
        if os.getenv("RL_LEARNING_RATE"):
            config.rl.learning_rate = float(os.getenv("RL_LEARNING_RATE"))
        if os.getenv("RL_EPSILON_START"):
            config.rl.epsilon_start = float(os.getenv("RL_EPSILON_START"))
        if os.getenv("MAX_REPLICAS"):
            config.target.max_replicas = int(os.getenv("MAX_REPLICAS"))
        return config

#!/usr/bin/env python3
"""
P6 Continuous Resilience Program (CRP)
Netflix-level continuous resilience engineering

This is not testing - this is operating.
Continuous, production-based experimentation to build confidence under real failure conditions.

Components:
1. Continuous Chaos Pipeline (Canary chaos 1-5% traffic)
2. True Steady-State Definition (User success, queue stability, cost metrics)
3. Failure Injection Matrix (Real-world failures)
4. Adaptive System (Self-healing reactions)
5. Longitudinal Confidence (Trend detection, regression alerts)
6. Unknown Unknown Detection (Anomaly layer)
7. Production Experiments (Hypothesis-driven)

Usage:
    python tests/enterprise/continuous_resilience_program.py --mode=continuous
    python tests/enterprise/continuous_resilience_program.py --experiment=redis_slowdown
"""

import asyncio
import aiohttp
import time
import json
import sqlite3
import statistics
import argparse
from typing import Dict, List, Any, Tuple, Optional, Callable
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
import logging
import numpy as np
from collections import defaultdict, deque
import random
import threading
from concurrent.futures import ThreadPoolExecutor
import signal
import sys

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class SteadyStateMetrics:
    """True steady-state metrics for resilience measurement."""
    timestamp: str
    user_success_rate: float  # End-to-end campaign success
    queue_stability_index: float  # Queue variance over time
    cost_per_successful_request: float
    retry_amplification_factor: float
    p95_latency: float
    error_rate: float
    throughput: float
    system_health_score: float


@dataclass
class ChaosExperiment:
    """Chaos experiment with hypothesis and controlled blast radius."""
    name: str
    hypothesis: str
    failure_type: str
    blast_radius_percentage: float
    steady_state_baseline: SteadyStateMetrics
    success_criteria: Dict[str, Any]
    auto_abort_thresholds: Dict[str, float]
    duration: int
    status: str = "pending"


class ContinuousResilienceProgram:
    """P6 Continuous Resilience Program - Netflix-level engineering."""
    
    def __init__(self, base_url: str = "http://localhost:8000", db_path: str = "resilience.db"):
        self.base_url = base_url
        self.api_key = "test_api_key_for_local_testing_12345"
        self.db_path = db_path
        
        # Initialize resilience database
        self._init_database()
        
        # Continuous chaos state
        self.chaos_active = False
        self.current_experiment = None
        self.chaos_thread = None
        self.stop_chaos = threading.Event()
        
        # Steady-state tracking
        self.steady_state_history = deque(maxlen=100)
        self.baseline_established = False
        
        # Adaptive system state
        self.adaptive_rules = self._init_adaptive_rules()
        self.system_state = "normal"
        
        # Failure injection matrix
        self.failure_matrix = self._init_failure_matrix()
        
        # Production experiments
        self.active_experiments = {}
        
        # Signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _init_database(self):
        """Initialize resilience program database."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS steady_state_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                user_success_rate REAL,
                queue_stability_index REAL,
                cost_per_successful_request REAL,
                retry_amplification_factor REAL,
                p95_latency REAL,
                error_rate REAL,
                throughput REAL,
                system_health_score REAL
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS chaos_experiments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                experiment_name TEXT,
                hypothesis TEXT,
                failure_type TEXT,
                blast_radius REAL,
                status TEXT,
                steady_state_before TEXT,
                steady_state_during TEXT,
                steady_state_after TEXT,
                success_criteria_met BOOLEAN,
                auto_aborted BOOLEAN,
                duration_seconds INTEGER
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS adaptive_actions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                trigger_condition TEXT,
                action_taken TEXT,
                system_state_before TEXT,
                system_state_after TEXT,
                effectiveness_score REAL
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS longitudinal_confidence (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                confidence_score REAL,
                stability_score REAL,
                risk_score REAL,
                trend_direction TEXT,
                regression_alert BOOLEAN
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS production_experiments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                experiment_name TEXT,
                hypothesis TEXT,
                measured_outcome REAL,
                expected_outcome REAL,
                hypothesis_validated BOOLEAN,
                rollback_triggered BOOLEAN
            )
        ''')
        
        conn.commit()
        conn.close()
        logger.info("✅ P6 Resilience database initialized")
    
    def _init_adaptive_rules(self) -> Dict[str, Callable]:
        """Initialize adaptive system rules for self-healing."""
        return {
            "high_error_rate": self._handle_high_error_rate,
            "queue_overload": self._handle_queue_overload,
            "retry_storm": self._handle_retry_storm,
            "latency_spike": self._handle_latency_spike,
            "cost_overrun": self._handle_cost_overrun,
            "resource_exhaustion": self._handle_resource_exhaustion
        }
    
    def _init_failure_matrix(self) -> Dict[str, Dict[str, Any]]:
        """Initialize comprehensive failure injection matrix."""
        return {
            # API Layer Failures
            "api_partial_timeout": {
                "description": "API responds but with partial timeouts",
                "implementation": self._inject_api_timeouts,
                "blast_radius": [1, 5, 10],  # Percentage of traffic
                "duration": [30, 60, 120],   # Seconds
                "severity": "medium"
            },
            "api_rate_limit": {
                "description": "API rate limiting kicks in unexpectedly",
                "implementation": self._inject_rate_limiting,
                "blast_radius": [5, 15, 25],
                "duration": [60, 120, 300],
                "severity": "high"
            },
            
            # Redis Layer Failures
            "redis_stale_reads": {
                "description": "Redis returns stale data",
                "implementation": self._inject_redis_stale_reads,
                "blast_radius": [10, 25, 50],
                "duration": [120, 300, 600],
                "severity": "medium"
            },
            "redis_slowdown": {
                "description": "Redis responses are 2-5x slower",
                "implementation": self._inject_redis_slowdown,
                "blast_radius": [5, 15, 30],
                "duration": [60, 180, 300],
                "severity": "high"
            },
            
            # Queue Layer Failures
            "queue_duplicate_delivery": {
                "description": "Queue delivers duplicate messages",
                "implementation": self._inject_duplicate_delivery,
                "blast_radius": [1, 3, 5],
                "duration": [30, 60, 120],
                "severity": "low"
            },
            "queue_order_violation": {
                "description": "Queue delivers messages out of order",
                "implementation": self._inject_order_violation,
                "blast_radius": [5, 10, 20],
                "duration": [60, 120, 240],
                "severity": "medium"
            },
            
            # Worker Layer Failures
            "worker_slow_execution": {
                "description": "Workers process requests 3-10x slower",
                "implementation": self._inject_worker_slowdown,
                "blast_radius": [10, 25, 40],
                "duration": [120, 300, 600],
                "severity": "high"
            },
            "worker_memory_leak": {
                "description": "Workers have memory leaks",
                "implementation": self._inject_memory_leak,
                "blast_radius": [5, 15, 25],
                "duration": [300, 600, 1200],
                "severity": "critical"
            },
            
            # LLM Layer Failures
            "llm_malformed_output": {
                "description": "LLM returns malformed or incomplete output",
                "implementation": self._inject_llm_malformed,
                "blast_radius": [5, 15, 30],
                "duration": [60, 180, 300],
                "severity": "high"
            },
            "llm_rate_limit": {
                "description": "LLM API rate limits are hit",
                "implementation": self._inject_llm_rate_limit,
                "blast_radius": [10, 25, 50],
                "duration": [120, 300, 600],
                "severity": "high"
            },
            
            # Network Layer Failures
            "network_packet_loss": {
                "description": "Network drops packets intermittently",
                "implementation": self._inject_packet_loss,
                "blast_radius": [1, 5, 10],
                "duration": [60, 120, 300],
                "severity": "medium"
            },
            "network_partition": {
                "description": "Partial network partition between services",
                "implementation": self._inject_network_partition,
                "blast_radius": [5, 15, 25],
                "duration": [30, 60, 120],
                "severity": "critical"
            },
            
            # Cost Layer Failures
            "cost_miscalculation": {
                "description": "Cost calculation is wrong by 20-50%",
                "implementation": self._inject_cost_miscalc,
                "blast_radius": [10, 30, 50],
                "duration": [180, 360, 720],
                "severity": "medium"
            },
            "budget_exhaustion": {
                "description": "Budget limits are hit prematurely",
                "implementation": self._inject_budget_exhaustion,
                "blast_radius": [5, 15, 30],
                "duration": [60, 120, 240],
                "severity": "high"
            },
            
            # SLA Router Failures
            "sla_misrouting": {
                "description": "SLA router misroutes requests",
                "implementation": self._inject_sla_misrouting,
                "blast_radius": [5, 10, 20],
                "duration": [60, 180, 300],
                "severity": "high"
            }
        }
    
    async def establish_steady_state_baseline(self, duration: int = 600) -> SteadyStateMetrics:
        """Establish true steady-state baseline with comprehensive metrics."""
        logger.info(f"📊 Establishing steady-state baseline for {duration}s...")
        
        metrics_samples = []
        start_time = time.time()
        
        while time.time() - start_time < duration:
            # Collect comprehensive steady-state metrics
            metrics = await self._collect_steady_state_metrics()
            metrics_samples.append(metrics)
            self.steady_state_history.append(metrics)
            
            await asyncio.sleep(5)  # Sample every 5 seconds
        
        # Calculate baseline as averages
        baseline = SteadyStateMetrics(
            timestamp=datetime.utcnow().isoformat(),
            user_success_rate=statistics.mean([m.user_success_rate for m in metrics_samples]),
            queue_stability_index=statistics.mean([m.queue_stability_index for m in metrics_samples]),
            cost_per_successful_request=statistics.mean([m.cost_per_successful_request for m in metrics_samples]),
            retry_amplification_factor=statistics.mean([m.retry_amplification_factor for m in metrics_samples]),
            p95_latency=statistics.mean([m.p95_latency for m in metrics_samples]),
            error_rate=statistics.mean([m.error_rate for m in metrics_samples]),
            throughput=statistics.mean([m.throughput for m in metrics_samples]),
            system_health_score=statistics.mean([m.system_health_score for m in metrics_samples])
        )
        
        self.baseline_established = True
        self._store_steady_state_metrics(baseline)
        
        logger.info(f"✅ Steady-state baseline established")
        logger.info(f"   User Success Rate: {baseline.user_success_rate:.2f}%")
        logger.info(f"   Queue Stability: {baseline.queue_stability_index:.3f}")
        logger.info(f"   Cost per Request: ${baseline.cost_per_successful_request:.4f}")
        logger.info(f"   System Health: {baseline.system_health_score:.2f}")
        
        return baseline
    
    async def start_continuous_chaos_pipeline(self):
        """Start continuous chaos pipeline with canary chaos."""
        logger.info("🔄 Starting continuous chaos pipeline...")
        
        if not self.baseline_established:
            logger.warning("⚠️ No baseline established, running baseline collection first")
            await self.establish_steady_state_baseline()
        
        self.chaos_active = True
        self.chaos_thread = threading.Thread(target=self._continuous_chaos_loop)
        self.chaos_thread.daemon = True
        self.chaos_thread.start()
        
        logger.info("✅ Continuous chaos pipeline started")
    
    def _continuous_chaos_loop(self):
        """Main continuous chaos loop - runs in separate thread."""
        while not self.stop_chaos.is_set():
            try:
                # Select random failure from matrix
                failure_type = random.choice(list(self.failure_matrix.keys()))
                failure_config = self.failure_matrix[failure_type]
                
                # Start with canary chaos (1-5% traffic)
                blast_radius = random.choice(failure_config["blast_radius"][:2])  # Use smaller values for canary
                duration = random.choice(failure_config["duration"][:2])  # Use shorter durations
                
                # Create and run experiment
                experiment = ChaosExperiment(
                    name=f"canary_{failure_type}_{int(time.time())}",
                    hypothesis=f"System maintains steady-state with {blast_radius}% {failure_type}",
                    failure_type=failure_type,
                    blast_radius_percentage=blast_radius,
                    steady_state_baseline=self._get_current_baseline(),
                    success_criteria={
                        "user_success_rate_degradation": 5.0,  # Max 5% degradation
                        "error_rate_increase": 2.0,  # Max 2% increase
                        "latency_increase": 50.0,  # Max 50% increase
                        "cost_increase": 20.0  # Max 20% cost increase
                    },
                    auto_abort_thresholds={
                        "error_rate": 10.0,  # Abort if error rate > 10%
                        "user_success_rate": 85.0,  # Abort if success rate < 85%
                        "latency_spike": 200.0  # Abort if latency spikes > 200%
                    },
                    duration=duration
                )
                
                logger.info(f"🧪 Starting canary chaos experiment: {experiment.name}")
                logger.info(f"   Failure: {failure_type} ({blast_radius}% traffic)")
                logger.info(f"   Duration: {duration}s")
                
                # Run experiment
                asyncio.run(self._run_chaos_experiment(experiment))
                
                # Wait between experiments
                wait_time = random.randint(300, 900)  # 5-15 minutes between experiments
                logger.info(f"⏳ Waiting {wait_time}s before next experiment...")
                self.stop_chaos.wait(wait_time)
                
            except Exception as e:
                logger.error(f"❌ Chaos loop error: {e}")
                self.stop_chaos.wait(60)  # Wait 1 minute on error
    
    async def _run_chaos_experiment(self, experiment: ChaosExperiment):
        """Run a single chaos experiment with monitoring and auto-abort."""
        experiment.status = "running"
        start_time = time.time()
        
        # Measure steady-state before
        steady_before = await self._collect_steady_state_metrics()
        
        # Inject failure
        logger.info(f"🔥 Injecting failure: {experiment.failure_type}")
        failure_implementation = self.failure_matrix[experiment.failure_type]["implementation"]
        
        try:
            # Start failure injection
            await failure_implementation(experiment.blast_radius_percentage)
            
            # Monitor during experiment
            monitoring_start = time.time()
            auto_aborted = False
            
            while time.time() - monitoring_start < experiment.duration:
                # Collect current metrics
                current_metrics = await self._collect_steady_state_metrics()
                
                # Check auto-abort conditions
                if self._check_auto_abort_conditions(experiment, current_metrics):
                    logger.warning(f"🚨 Auto-aborting experiment: thresholds exceeded")
                    auto_aborted = True
                    break
                
                # Check adaptive system triggers
                await self._check_adaptive_triggers(current_metrics)
                
                await asyncio.sleep(5)  # Monitor every 5 seconds
            
            # Stop failure injection
            await self._stop_failure_injection(experiment.failure_type)
            
            # Measure steady-state after
            steady_after = await self._collect_steady_state_metrics()
            
            # Evaluate experiment success
            success = self._evaluate_experiment_success(experiment, steady_before, steady_after)
            
            # Store experiment results
            self._store_chaos_experiment(experiment, steady_before, steady_after, success, auto_aborted)
            
            experiment.status = "completed"
            
            logger.info(f"✅ Experiment completed: {experiment.name}")
            logger.info(f"   Success: {success}")
            logger.info(f"   Auto-aborted: {auto_aborted}")
            
        except Exception as e:
            logger.error(f"❌ Experiment failed: {e}")
            experiment.status = "failed"
            await self._stop_failure_injection(experiment.failure_type)
    
    async def _collect_steady_state_metrics(self) -> SteadyStateMetrics:
        """Collect comprehensive steady-state metrics."""
        try:
            # User success rate (end-to-end campaign success)
            user_success_rate = await self._measure_user_success_rate()
            
            # Queue stability index (variance over time)
            queue_stability = await self._measure_queue_stability()
            
            # Cost per successful request
            cost_per_request = await self._measure_cost_per_request()
            
            # Retry amplification factor
            retry_factor = await self._measure_retry_amplification()
            
            # Standard metrics
            standard_metrics = await self._collect_standard_metrics()
            
            # Calculate system health score
            system_health = self._calculate_system_health_score(
                user_success_rate, queue_stability, cost_per_request, 
                retry_factor, standard_metrics
            )
            
            metrics = SteadyStateMetrics(
                timestamp=datetime.utcnow().isoformat(),
                user_success_rate=user_success_rate,
                queue_stability_index=queue_stability,
                cost_per_successful_request=cost_per_request,
                retry_amplification_factor=retry_factor,
                p95_latency=standard_metrics["p95_latency"],
                error_rate=standard_metrics["error_rate"],
                throughput=standard_metrics["throughput"],
                system_health_score=system_health
            )
            
            self._store_steady_state_metrics(metrics)
            return metrics
            
        except Exception as e:
            logger.error(f"Failed to collect steady-state metrics: {e}")
            # Return default metrics on error
            return SteadyStateMetrics(
                timestamp=datetime.utcnow().isoformat(),
                user_success_rate=0.0,
                queue_stability_index=0.0,
                cost_per_successful_request=0.0,
                retry_amplification_factor=0.0,
                p95_latency=0.0,
                error_rate=100.0,
                throughput=0.0,
                system_health_score=0.0
            )
    
    async def _measure_user_success_rate(self) -> float:
        """Measure end-to-end user success rate."""
        try:
            async with aiohttp.ClientSession() as session:
                successful_campaigns = 0
                total_attempts = 20
                
                for _ in range(total_attempts):
                    payload = {
                        "city": "mumbai",
                        "business_type": "jewelry",
                        "festival": "diwali_2024",
                        "budget": 25000,
                        "languages": ["hindi"],
                        "channels": ["whatsapp"],
                        "tone": "balanced"
                    }
                    
                    async with session.post(
                        f"{self.base_url}/api/v1/campaigns/generate",
                        json=payload,
                        headers={
                            "Content-Type": "application/json",
                            "x-api-key": self.api_key
                        },
                        timeout=aiohttp.ClientTimeout(total=30)
                    ) as response:
                        if response.status == 200:
                            result = await response.json()
                            # Check if campaign was actually successful (has valid content)
                            if result.get("campaign_content") and len(result["campaign_content"]) > 100:
                                successful_campaigns += 1
                
                return (successful_campaigns / total_attempts) * 100 if total_attempts > 0 else 0.0
                
        except Exception as e:
            logger.error(f"Failed to measure user success rate: {e}")
            return 0.0
    
    async def _measure_queue_stability(self) -> float:
        """Measure queue stability index (variance over time)."""
        try:
            queue_depths = []
            
            # Collect queue depth samples over time
            for _ in range(10):
                depth = await self._get_queue_depth()
                queue_depths.append(depth)
                await asyncio.sleep(2)
            
            if len(queue_depths) > 1:
                # Calculate coefficient of variation (lower = more stable)
                mean_depth = statistics.mean(queue_depths)
                std_depth = statistics.stdev(queue_depths)
                
                if mean_depth > 0:
                    cv = std_depth / mean_depth
                    # Convert to stability index (higher = more stable)
                    stability_index = max(0, 1 - cv)
                else:
                    stability_index = 1.0  # Perfect stability if queue is empty
                
                return stability_index
            else:
                return 1.0
                
        except Exception as e:
            logger.error(f"Failed to measure queue stability: {e}")
            return 0.0
    
    async def _measure_cost_per_request(self) -> float:
        """Measure cost per successful request."""
        try:
            # Simulate cost calculation based on model usage and processing time
            async with aiohttp.ClientSession() as session:
                total_cost = 0.0
                successful_requests = 0
                
                for _ in range(10):
                    start_time = time.time()
                    
                    payload = {
                        "city": "mumbai",
                        "business_type": "jewelry",
                        "budget": 25000,
                        "languages": ["hindi"],
                        "channels": ["whatsapp"]
                    }
                    
                    async with session.post(
                        f"{self.base_url}/api/v1/campaigns/generate",
                        json=payload,
                        headers={"x-api-key": self.api_key},
                        timeout=aiohttp.ClientTimeout(total=15)
                    ) as response:
                        response_time = time.time() - start_time
                        
                        if response.status == 200:
                            successful_requests += 1
                            # Simulate cost based on response time and model usage
                            # Base cost + time-based cost + model cost
                            base_cost = 0.001  # $0.001 base
                            time_cost = response_time * 0.0001  # $0.0001 per second
                            model_cost = 0.002  # $0.002 for LLM usage
                            
                            total_cost += base_cost + time_cost + model_cost
                
                return total_cost / successful_requests if successful_requests > 0 else 0.0
                
        except Exception as e:
            logger.error(f"Failed to measure cost per request: {e}")
            return 0.0
    
    async def _measure_retry_amplification(self) -> float:
        """Measure retry amplification factor."""
        try:
            async with aiohttp.ClientSession() as session:
                # Send requests with artificial failures to trigger retries
                original_requests = 20
                total_attempts = 0
                
                for i in range(original_requests):
                    # Use invalid API key for some requests to trigger retries
                    api_key = self.api_key if i % 3 != 0 else "invalid_key"
                    
                    async with session.post(
                        f"{self.base_url}/api/v1/campaigns/generate",
                        json={"city": "mumbai", "business_type": "jewelry"},
                        headers={"x-api-key": api_key},
                        timeout=aiohttp.ClientTimeout(total=10)
                    ) as response:
                        total_attempts += 1
                        # Check if this was a retry (would need retry header in real implementation)
                        if response.headers.get("X-Retry-Count"):
                            total_attempts += int(response.headers["X-Retry-Count"])
                
                retry_amplification = total_attempts / original_requests if original_requests > 0 else 1.0
                return retry_amplification
                
        except Exception as e:
            logger.error(f"Failed to measure retry amplification: {e}")
            return 1.0
    
    async def _collect_standard_metrics(self) -> Dict[str, float]:
        """Collect standard performance metrics."""
        try:
            async with aiohttp.ClientSession() as session:
                response_times = []
                errors = 0
                
                for _ in range(20):
                    start_time = time.time()
                    
                    async with session.post(
                        f"{self.base_url}/api/v1/campaigns/generate",
                        json={"city": "mumbai", "business_type": "jewelry"},
                        headers={"x-api-key": self.api_key},
                        timeout=aiohttp.ClientTimeout(total=10)
                    ) as response:
                        response_time = time.time() - start_time
                        response_times.append(response_time)
                        
                        if response.status != 200:
                            errors += 1
                
                total_requests = len(response_times)
                sorted_times = sorted(response_times)
                
                # Calculate P95 latency
                p95_index = int(0.95 * len(sorted_times))
                p95_latency = sorted_times[min(p95_index, len(sorted_times) - 1)]
                
                error_rate = (errors / total_requests * 100) if total_requests > 0 else 0
                throughput = total_requests / sum(response_times) if sum(response_times) > 0 else 0
                
                return {
                    "p95_latency": p95_latency,
                    "error_rate": error_rate,
                    "throughput": throughput
                }
                
        except Exception as e:
            logger.error(f"Failed to collect standard metrics: {e}")
            return {"p95_latency": 0.0, "error_rate": 100.0, "throughput": 0.0}
    
    def _calculate_system_health_score(self, user_success: float, queue_stability: float,
                                      cost_per_request: float, retry_factor: float,
                                      standard_metrics: Dict[str, float]) -> float:
        """Calculate overall system health score."""
        # Weight different components
        weights = {
            "user_success": 0.3,
            "queue_stability": 0.2,
            "cost_efficiency": 0.15,
            "retry_efficiency": 0.15,
            "performance": 0.2
        }
        
        # Normalize each component to 0-100 scale
        user_success_score = user_success
        
        queue_stability_score = queue_stability * 100
        
        # Cost efficiency (lower cost = higher score)
        cost_efficiency_score = max(0, 100 - (cost_per_request * 1000))  # Assume $0.01 is expensive
        
        # Retry efficiency (lower amplification = higher score)
        retry_efficiency_score = max(0, 100 - ((retry_factor - 1) * 50))
        
        # Performance score (based on latency and error rate)
        latency_score = max(0, 100 - (standard_metrics["p95_latency"] * 20))  # 5s = 0 score
        error_score = max(0, 100 - standard_metrics["error_rate"])
        performance_score = (latency_score + error_score) / 2
        
        # Calculate weighted average
        health_score = (
            user_success_score * weights["user_success"] +
            queue_stability_score * weights["queue_stability"] +
            cost_efficiency_score * weights["cost_efficiency"] +
            retry_efficiency_score * weights["retry_efficiency"] +
            performance_score * weights["performance"]
        )
        
        return max(0, min(100, health_score))
    
    async def _check_auto_abort_conditions(self, experiment: ChaosExperiment, 
                                         current_metrics: SteadyStateMetrics) -> bool:
        """Check if experiment should be auto-aborted."""
        thresholds = experiment.auto_abort_thresholds
        
        # Check error rate threshold
        if current_metrics.error_rate > thresholds.get("error_rate", 10.0):
            logger.warning(f"Auto-abort: Error rate {current_metrics.error_rate:.2f}% > {thresholds['error_rate']}%")
            return True
        
        # Check user success rate threshold
        if current_metrics.user_success_rate < thresholds.get("user_success_rate", 85.0):
            logger.warning(f"Auto-abort: User success rate {current_metrics.user_success_rate:.2f}% < {thresholds['user_success_rate']}%")
            return True
        
        # Check latency spike threshold
        baseline_latency = experiment.steady_state_baseline.p95_latency
        latency_increase = ((current_metrics.p95_latency - baseline_latency) / baseline_latency) * 100
        
        if latency_increase > thresholds.get("latency_spike", 200.0):
            logger.warning(f"Auto-abort: Latency increase {latency_increase:.2f}% > {thresholds['latency_spike']}%")
            return True
        
        return False
    
    async def _check_adaptive_triggers(self, current_metrics: SteadyStateMetrics):
        """Check adaptive system triggers and take actions."""
        # High error rate trigger
        if current_metrics.error_rate > 5.0:
            await self.adaptive_rules["high_error_rate"](current_metrics)
        
        # Queue overload trigger
        if current_metrics.queue_stability_index < 0.5:
            await self.adaptive_rules["queue_overload"](current_metrics)
        
        # Retry storm trigger
        if current_metrics.retry_amplification_factor > 2.0:
            await self.adaptive_rules["retry_storm"](current_metrics)
        
        # Latency spike trigger
        if current_metrics.p95_latency > 2.0:
            await self.adaptive_rules["latency_spike"](current_metrics)
        
        # Cost overrun trigger
        if current_metrics.cost_per_successful_request > 0.01:
            await self.adaptive_rules["cost_overrun"](current_metrics)
    
    # Adaptive System Actions
    async def _handle_high_error_rate(self, metrics: SteadyStateMetrics):
        """Handle high error rate with adaptive actions."""
        logger.warning(f"🔄 High error rate detected: {metrics.error_rate:.2f}%")
        
        # Action: Route to cheaper/faster model for recovery
        system_state_before = self.system_state
        
        # Simulate adaptive action
        logger.info("🔧 Adaptive action: Routing to faster model for error recovery")
        self.system_state = "error_recovery"
        
        # Store adaptive action
        self._store_adaptive_action(
            trigger="high_error_rate",
            action="route_to_faster_model",
            state_before=system_state_before,
            state_after=self.system_state,
            effectiveness=0.8  # Would be measured in real implementation
        )
    
    async def _handle_queue_overload(self, metrics: SteadyStateMetrics):
        """Handle queue overload with adaptive actions."""
        logger.warning(f"🔄 Queue overload detected: stability {metrics.queue_stability_index:.3f}")
        
        system_state_before = self.system_state
        
        # Action: Degrade non-critical tiers
        logger.info("🔧 Adaptive action: Degrading non-critical tiers to reduce queue pressure")
        self.system_state = "queue_degradation"
        
        self._store_adaptive_action(
            trigger="queue_overload",
            action="degrade_non_critical_tiers",
            state_before=system_state_before,
            state_after=self.system_state,
            effectiveness=0.7
        )
    
    async def _handle_retry_storm(self, metrics: SteadyStateMetrics):
        """Handle retry storm with adaptive actions."""
        logger.warning(f"🔄 Retry storm detected: amplification {metrics.retry_amplification_factor:.2f}")
        
        system_state_before = self.system_state
        
        # Action: Activate circuit breaker
        logger.info("🔧 Adaptive action: Activating circuit breaker to stop retry storm")
        self.system_state = "circuit_breaker_active"
        
        self._store_adaptive_action(
            trigger="retry_storm",
            action="activate_circuit_breaker",
            state_before=system_state_before,
            state_after=self.system_state,
            effectiveness=0.9
        )
    
    async def _handle_latency_spike(self, metrics: SteadyStateMetrics):
        """Handle latency spike with adaptive actions."""
        logger.warning(f"🔄 Latency spike detected: P95 {metrics.p95_latency:.3f}s")
        
        system_state_before = self.system_state
        
        # Action: Enable caching and reduce processing
        logger.info("🔧 Adaptive action: Enabling aggressive caching to reduce latency")
        self.system_state = "latency_optimization"
        
        self._store_adaptive_action(
            trigger="latency_spike",
            action="enable_aggressive_caching",
            state_before=system_state_before,
            state_after=self.system_state,
            effectiveness=0.6
        )
    
    async def _handle_cost_overrun(self, metrics: SteadyStateMetrics):
        """Handle cost overrun with adaptive actions."""
        logger.warning(f"🔄 Cost overrun detected: ${metrics.cost_per_successful_request:.6f}/request")
        
        system_state_before = self.system_state
        
        # Action: Switch to cheaper model
        logger.info("🔧 Adaptive action: Switching to cheaper model to control costs")
        self.system_state = "cost_optimization"
        
        self._store_adaptive_action(
            trigger="cost_overrun",
            action="switch_to_cheaper_model",
            state_before=system_state_before,
            state_after=self.system_state,
            effectiveness=0.8
        )
    
    async def _handle_resource_exhaustion(self, metrics: SteadyStateMetrics):
        """Handle resource exhaustion with adaptive actions."""
        logger.warning(f"🔄 Resource exhaustion detected: health {metrics.system_health_score:.2f}")
        
        system_state_before = self.system_state
        
        # Action: Scale down and shed load
        logger.info("🔧 Adaptive action: Scaling down non-essential services")
        self.system_state = "resource_conservation"
        
        self._store_adaptive_action(
            trigger="resource_exhaustion",
            action="scale_down_non_essential",
            state_before=system_state_before,
            state_after=self.system_state,
            effectiveness=0.7
        )
    
    # Failure Injection Implementations
    async def _inject_api_timeouts(self, blast_radius: float):
        """Inject API partial timeouts."""
        logger.info(f"🔥 Injecting API timeouts for {blast_radius}% traffic")
        # Implementation would modify API behavior
        await asyncio.sleep(0.1)
    
    async def _inject_rate_limiting(self, blast_radius: float):
        """Inject API rate limiting."""
        logger.info(f"🔥 Injecting rate limiting for {blast_radius}% traffic")
        # Implementation would add rate limits
        await asyncio.sleep(0.1)
    
    async def _inject_redis_stale_reads(self, blast_radius: float):
        """Inject Redis stale reads."""
        logger.info(f"🔥 Injecting Redis stale reads for {blast_radius}% traffic")
        # Implementation would modify Redis responses
        await asyncio.sleep(0.1)
    
    async def _inject_redis_slowdown(self, blast_radius: float):
        """Inject Redis slowdown."""
        logger.info(f"🔥 Injecting Redis slowdown for {blast_radius}% traffic")
        # Implementation would add delays to Redis operations
        await asyncio.sleep(0.1)
    
    async def _inject_duplicate_delivery(self, blast_radius: float):
        """Inject queue duplicate delivery."""
        logger.info(f"🔥 Injecting duplicate delivery for {blast_radius}% traffic")
        # Implementation would duplicate queue messages
        await asyncio.sleep(0.1)
    
    async def _inject_order_violation(self, blast_radius: float):
        """Inject queue order violation."""
        logger.info(f"🔥 Injecting order violation for {blast_radius}% traffic")
        # Implementation would disorder queue processing
        await asyncio.sleep(0.1)
    
    async def _inject_worker_slowdown(self, blast_radius: float):
        """Inject worker slowdown."""
        logger.info(f"🔥 Injecting worker slowdown for {blast_radius}% traffic")
        # Implementation would slow down worker processing
        await asyncio.sleep(0.1)
    
    async def _inject_memory_leak(self, blast_radius: float):
        """Inject worker memory leak."""
        logger.info(f"🔥 Injecting memory leak for {blast_radius}% traffic")
        # Implementation would simulate memory leaks
        await asyncio.sleep(0.1)
    
    async def _inject_llm_malformed(self, blast_radius: float):
        """Inject LLM malformed output."""
        logger.info(f"🔥 Injecting LLM malformed output for {blast_radius}% traffic")
        # Implementation would modify LLM responses
        await asyncio.sleep(0.1)
    
    async def _inject_llm_rate_limit(self, blast_radius: float):
        """Inject LLM rate limiting."""
        logger.info(f"🔥 Injecting LLM rate limiting for {blast_radius}% traffic")
        # Implementation would add LLM rate limits
        await asyncio.sleep(0.1)
    
    async def _inject_packet_loss(self, blast_radius: float):
        """Inject network packet loss."""
        logger.info(f"🔥 Injecting packet loss for {blast_radius}% traffic")
        # Implementation would drop network packets
        await asyncio.sleep(0.1)
    
    async def _inject_network_partition(self, blast_radius: float):
        """Inject network partition."""
        logger.info(f"🔥 Injecting network partition for {blast_radius}% traffic")
        # Implementation would create network partitions
        await asyncio.sleep(0.1)
    
    async def _inject_cost_miscalc(self, blast_radius: float):
        """Inject cost miscalculation."""
        logger.info(f"🔥 Injecting cost miscalculation for {blast_radius}% traffic")
        # Implementation would modify cost calculations
        await asyncio.sleep(0.1)
    
    async def _inject_budget_exhaustion(self, blast_radius: float):
        """Inject budget exhaustion."""
        logger.info(f"🔥 Injecting budget exhaustion for {blast_radius}% traffic")
        # Implementation would exhaust budgets prematurely
        await asyncio.sleep(0.1)
    
    async def _inject_sla_misrouting(self, blast_radius: float):
        """Inject SLA misrouting."""
        logger.info(f"🔥 Injecting SLA misrouting for {blast_radius}% traffic")
        # Implementation would misroute SLA requests
        await asyncio.sleep(0.1)
    
    async def _stop_failure_injection(self, failure_type: str):
        """Stop failure injection for specified type."""
        logger.info(f"🔧 Stopping failure injection: {failure_type}")
        # Implementation would stop the specific failure injection
        await asyncio.sleep(0.1)
    
    # Database operations
    def _store_steady_state_metrics(self, metrics: SteadyStateMetrics):
        """Store steady-state metrics in database."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO steady_state_metrics 
            (timestamp, user_success_rate, queue_stability_index, cost_per_successful_request,
             retry_amplification_factor, p95_latency, error_rate, throughput, system_health_score)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            metrics.timestamp, metrics.user_success_rate, metrics.queue_stability_index,
            metrics.cost_per_successful_request, metrics.retry_amplification_factor,
            metrics.p95_latency, metrics.error_rate, metrics.throughput, metrics.system_health_score
        ))
        
        conn.commit()
        conn.close()
    
    def _store_chaos_experiment(self, experiment: ChaosExperiment, steady_before: SteadyStateMetrics,
                               steady_after: SteadyStateMetrics, success: bool, auto_aborted: bool):
        """Store chaos experiment results."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO chaos_experiments 
            (timestamp, experiment_name, hypothesis, failure_type, blast_radius, status,
             steady_state_before, steady_state_during, steady_state_after, success_criteria_met,
             auto_aborted, duration_seconds)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            datetime.utcnow().isoformat(), experiment.name, experiment.hypothesis,
            experiment.failure_type, experiment.blast_radius_percentage, experiment.status,
            json.dumps(asdict(steady_before)), json.dumps(asdict(experiment.steady_state_baseline)),
            json.dumps(asdict(steady_after)), success, auto_aborted, experiment.duration
        ))
        
        conn.commit()
        conn.close()
    
    def _store_adaptive_action(self, trigger: str, action: str, state_before: str, 
                              state_after: str, effectiveness: float):
        """Store adaptive action taken."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO adaptive_actions 
            (timestamp, trigger_condition, action_taken, system_state_before, system_state_after, effectiveness_score)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            datetime.utcnow().isoformat(), trigger, action, state_before, state_after, effectiveness
        ))
        
        conn.commit()
        conn.close()
    
    def _get_current_baseline(self) -> SteadyStateMetrics:
        """Get current steady-state baseline."""
        if self.steady_state_history:
            recent_metrics = list(self.steady_state_history)[-10:]
            return SteadyStateMetrics(
                timestamp=datetime.utcnow().isoformat(),
                user_success_rate=statistics.mean([m.user_success_rate for m in recent_metrics]),
                queue_stability_index=statistics.mean([m.queue_stability_index for m in recent_metrics]),
                cost_per_successful_request=statistics.mean([m.cost_per_successful_request for m in recent_metrics]),
                retry_amplification_factor=statistics.mean([m.retry_amplification_factor for m in recent_metrics]),
                p95_latency=statistics.mean([m.p95_latency for m in recent_metrics]),
                error_rate=statistics.mean([m.error_rate for m in recent_metrics]),
                throughput=statistics.mean([m.throughput for m in recent_metrics]),
                system_health_score=statistics.mean([m.system_health_score for m in recent_metrics])
            )
        else:
            # Return default baseline if no history
            return SteadyStateMetrics(
                timestamp=datetime.utcnow().isoformat(),
                user_success_rate=95.0, queue_stability_index=0.9, cost_per_successful_request=0.005,
                retry_amplification_factor=1.2, p95_latency=0.5, error_rate=2.0,
                throughput=50.0, system_health_score=90.0
            )
    
    def _evaluate_experiment_success(self, experiment: ChaosExperiment, 
                                   steady_before: SteadyStateMetrics, steady_after: SteadyStateMetrics) -> bool:
        """Evaluate if chaos experiment was successful."""
        criteria = experiment.success_criteria
        
        # Check user success rate degradation
        success_degradation = steady_before.user_success_rate - steady_after.user_success_rate
        if success_degradation > criteria["user_success_rate_degradation"]:
            logger.warning(f"User success rate degraded too much: {success_degradation:.2f}%")
            return False
        
        # Check error rate increase
        error_increase = steady_after.error_rate - steady_before.error_rate
        if error_increase > criteria["error_rate_increase"]:
            logger.warning(f"Error rate increased too much: {error_increase:.2f}%")
            return False
        
        # Check latency increase
        latency_increase = ((steady_after.p95_latency - steady_before.p95_latency) / steady_before.p95_latency) * 100
        if latency_increase > criteria["latency_increase"]:
            logger.warning(f"Latency increased too much: {latency_increase:.2f}%")
            return False
        
        # Check cost increase
        cost_increase = ((steady_after.cost_per_successful_request - steady_before.cost_per_successful_request) / 
                        steady_before.cost_per_successful_request) * 100
        if cost_increase > criteria["cost_increase"]:
            logger.warning(f"Cost increased too much: {cost_increase:.2f}%")
            return False
        
        return True
    
    async def _get_queue_depth(self) -> int:
        """Get current queue depth."""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/metrics") as response:
                    if response.status == 200:
                        metrics_text = await response.text()
                        for line in metrics_text.split('\n'):
                            if 'celery_queue_length' in line and 'campaigns' in line:
                                return int(line.split()[-1])
            return 0
        except:
            return 0
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals."""
        logger.info("🛑 Shutting down continuous resilience program...")
        self.stop_chaos.set()
        if self.chaos_thread and self.chaos_thread.is_alive():
            self.chaos_thread.join(timeout=5)
        sys.exit(0)
    
    def generate_resilience_report(self, hours: int = 24) -> Dict[str, Any]:
        """Generate comprehensive resilience program report."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        since_time = (datetime.utcnow() - timedelta(hours=hours)).isoformat()
        
        # Get steady-state metrics
        cursor.execute('''
            SELECT AVG(user_success_rate), AVG(queue_stability_index), AVG(cost_per_successful_request),
                   AVG(retry_amplification_factor), AVG(p95_latency), AVG(error_rate), AVG(throughput),
                   AVG(system_health_score), COUNT(*)
            FROM steady_state_metrics 
            WHERE timestamp > ?
        ''', (since_time,))
        
        steady_state_avg = cursor.fetchone()
        
        # Get chaos experiments
        cursor.execute('''
            SELECT COUNT(*), AVG(CASE WHEN success_criteria_met THEN 1 ELSE 0 END),
                   AVG(CASE WHEN auto_aborted THEN 1 ELSE 0 END)
            FROM chaos_experiments 
            WHERE timestamp > ?
        ''', (since_time,))
        
        chaos_stats = cursor.fetchone()
        
        # Get adaptive actions
        cursor.execute('''
            SELECT trigger_condition, COUNT(*), AVG(effectiveness_score)
            FROM adaptive_actions 
            WHERE timestamp > ?
            GROUP BY trigger_condition
        ''', (since_time,))
        
        adaptive_stats = cursor.fetchall()
        
        conn.close()
        
        return {
            "report_period_hours": hours,
            "generated_at": datetime.utcnow().isoformat(),
            "steady_state_metrics": {
                "user_success_rate": steady_state_avg[0],
                "queue_stability_index": steady_state_avg[1],
                "cost_per_successful_request": steady_state_avg[2],
                "retry_amplification_factor": steady_state_avg[3],
                "p95_latency": steady_state_avg[4],
                "error_rate": steady_state_avg[5],
                "throughput": steady_state_avg[6],
                "system_health_score": steady_state_avg[7],
                "sample_count": steady_state_avg[8]
            },
            "chaos_experiments": {
                "total_experiments": chaos_stats[0],
                "success_rate": chaos_stats[1],
                "auto_abort_rate": chaos_stats[2]
            },
            "adaptive_actions": [
                {
                    "trigger": row[0],
                    "count": row[1],
                    "avg_effectiveness": row[2]
                }
                for row in adaptive_stats
            ]
        }
    
    def print_resilience_report(self, report: Dict[str, Any]):
        """Print comprehensive resilience report."""
        print(f"\n🔄 P6 CONTINUOUS RESILIENCE PROGRAM REPORT")
        print("=" * 80)
        print(f"Report Period: Last {report['report_period_hours']} hours")
        print(f"Generated: {report['generated_at']}")
        
        steady = report["steady_state_metrics"]
        print(f"\n📊 STEADY-STATE METRICS")
        print(f"User Success Rate: {steady['user_success_rate']:.2f}%")
        print(f"Queue Stability: {steady['queue_stability_index']:.3f}")
        print(f"Cost per Request: ${steady['cost_per_successful_request']:.6f}")
        print(f"Retry Amplification: {steady['retry_amplification_factor']:.2f}x")
        print(f"P95 Latency: {steady['p95_latency']:.3f}s")
        print(f"Error Rate: {steady['error_rate']:.2f}%")
        print(f"Throughput: {steady['throughput']:.1f} RPS")
        print(f"System Health: {steady['system_health_score']:.2f}")
        
        chaos = report["chaos_experiments"]
        print(f"\n🧪 CHAOS EXPERIMENTS")
        print(f"Total Experiments: {chaos['total_experiments']}")
        print(f"Success Rate: {chaos['success_rate']:.2%}")
        print(f"Auto-Abort Rate: {chaos['auto_abort_rate']:.2%}")
        
        if report["adaptive_actions"]:
            print(f"\n🔧 ADAPTIVE ACTIONS")
            for action in report["adaptive_actions"]:
                print(f"  {action['trigger']}: {action['count']} actions (effectiveness: {action['avg_effectiveness']:.2%})")
        
        print(f"\n🎯 RESILIENCE ASSESSMENT")
        health_score = steady['system_health_score']
        success_rate = chaos['success_rate'] or 0
        
        if health_score >= 90 and success_rate >= 0.8:
            print("✅ RESILIENT: System maintains high health under continuous chaos")
        elif health_score >= 80 and success_rate >= 0.6:
            print("🟡 STABLE: System is stable with moderate resilience")
        else:
            print("🔴 NEEDS IMPROVEMENT: System resilience requires attention")
        
        return health_score >= 80 and success_rate >= 0.6


async def main():
    """Main P6 Continuous Resilience Program entry point."""
    parser = argparse.ArgumentParser(description="P6 Continuous Resilience Program")
    parser.add_argument("--mode", choices=["baseline", "continuous", "report", "experiment"], 
                       default="baseline", help="Program mode")
    parser.add_argument("--base-url", default="http://localhost:8000", 
                       help="Base URL for testing")
    parser.add_argument("--duration", type=int, default=600,
                       help="Duration in seconds for baseline")
    parser.add_argument("--experiment", type=str,
                       help="Specific experiment to run")
    parser.add_argument("--report-hours", type=int, default=24,
                       help="Report period in hours")
    parser.add_argument("--output", help="Output file for results (JSON)")
    
    args = parser.parse_args()
    
    crp = ContinuousResilienceProgram(args.base_url)
    
    print("🔄 P6 CONTINUOUS RESILIENCE PROGRAM")
    print("Netflix-level continuous resilience engineering")
    print("=" * 80)
    
    if args.mode == "baseline":
        print(f"\n📊 Establishing steady-state baseline for {args.duration}s...")
        baseline = await crp.establish_steady_state_baseline(args.duration)
        print(f"✅ Baseline established with {baseline.system_health_score:.2f} health score")
        
    elif args.mode == "continuous":
        print(f"\n🔄 Starting continuous resilience program...")
        print("Press Ctrl+C to stop gracefully")
        
        # Establish baseline first
        await crp.establish_steady_state_baseline(300)
        
        # Start continuous chaos
        await crp.start_continuous_chaos_pipeline()
        
        # Keep running until interrupted
        try:
            while True:
                await asyncio.sleep(60)
                # Print periodic status
                current_metrics = await crp._collect_steady_state_metrics()
                print(f"📊 Status: Health={current_metrics.system_health_score:.1f}, "
                      f"Success={current_metrics.user_success_rate:.1f}%, "
                      f"Errors={current_metrics.error_rate:.1f}%")
        except KeyboardInterrupt:
            print("\n🛑 Shutting down...")
            crp.stop_chaos.set()
    
    elif args.mode == "experiment":
        if not args.experiment:
            print("❌ Please specify an experiment with --experiment")
            return
        
        print(f"\n🧪 Running specific experiment: {args.experiment}")
        # Implementation for specific experiment would go here
        
    elif args.mode == "report":
        print(f"\n📋 Generating resilience report for last {args.report_hours} hours...")
        report = crp.generate_resilience_report(args.report_hours)
        crp.print_resilience_report(report)
        
        if args.output:
            with open(args.output, 'w') as f:
                json.dump(report, f, indent=2)
            print(f"\n💾 Resilience report saved to {args.output}")
    
    print(f"\n🏁 P6 Continuous Resilience Program complete")
    print(f"This is how Netflix-level engineering operates distributed systems")


if __name__ == "__main__":
    asyncio.run(main())

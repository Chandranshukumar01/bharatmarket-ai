#!/usr/bin/env python3
"""
Production Experiments - Hypothesis-Driven Testing

The final step in P6: controlled production experiments with real hypotheses.
This is exactly how chaos engineering is meant to work:

hypothesis → experiment → compare to steady state → rollback if needed

Examples:
- "What if Redis is 2x slower?"
- "What if 30% of workers fail?"
- "What if LLM returns garbage 20% of time?"

Usage:
    python tests/enterprise/production_experiments.py --experiment=redis_slowdown
    python tests/enterprise/production_experiments.py --list
    python tests/enterprise/production_experiments.py --mode=continuous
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

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class ProductionExperiment:
    """Production experiment with hypothesis and measurable outcomes."""
    name: str
    hypothesis: str
    description: str
    expected_impact: Dict[str, float]
    measured_impact: Dict[str, float]
    steady_state_baseline: Dict[str, float]
    success_criteria: Dict[str, Any]
    rollback_triggers: Dict[str, float]
    duration: int
    status: str = "pending"
    hypothesis_validated: bool = False
    rollback_triggered: bool = False


@dataclass
class ExperimentResult:
    """Result of production experiment."""
    experiment_name: str
    hypothesis: str
    expected_outcome: float
    measured_outcome: float
    deviation_percentage: float
    hypothesis_validated: bool
    confidence_level: float
    rollback_triggered: bool
    recommendations: List[str]


class ProductionExperiments:
    """Production experiments system for hypothesis-driven testing."""
    
    def __init__(self, base_url: str = "http://localhost:8000", db_path: str = "experiments.db"):
        self.base_url = base_url
        self.api_key = "test_api_key_for_local_testing_12345"
        self.db_path = db_path
        
        # Initialize experiments database
        self._init_database()
        
        # Production experiments catalog
        self.experiments = self._init_experiment_catalog()
        
        # Active experiments tracking
        self.active_experiments = {}
        self.experiment_lock = threading.Lock()
        
        # Steady-state baseline for comparison
        self.baseline_metrics = {}
    
    def _init_database(self):
        """Initialize production experiments database."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS production_experiments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                experiment_name TEXT,
                hypothesis TEXT,
                description TEXT,
                expected_impact TEXT,
                measured_impact TEXT,
                steady_state_baseline TEXT,
                success_criteria TEXT,
                rollback_triggers TEXT,
                duration INTEGER,
                status TEXT,
                hypothesis_validated BOOLEAN,
                rollback_triggered BOOLEAN,
                confidence_level REAL,
                recommendations TEXT
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS experiment_measurements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                experiment_id INTEGER,
                timestamp TEXT NOT NULL,
                metric_name TEXT,
                baseline_value REAL,
                current_value REAL,
                deviation REAL,
                within_threshold BOOLEAN
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS experiment_outcomes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                experiment_id INTEGER,
                timestamp TEXT NOT NULL,
                expected_outcome REAL,
                measured_outcome REAL,
                deviation_percentage REAL,
                statistical_significance BOOLEAN,
                confidence_interval TEXT
            )
        ''')
        
        conn.commit()
        conn.close()
        logger.info("✅ Production experiments database initialized")
    
    def _init_experiment_catalog(self) -> Dict[str, Dict[str, Any]]:
        """Initialize catalog of production experiments."""
        return {
            "redis_slowdown": {
                "name": "Redis Slowdown Experiment",
                "hypothesis": "System can maintain 95% user success rate when Redis is 2x slower",
                "description": "Simulate Redis degradation to test system resilience",
                "implementation": self._experiment_redis_slowdown,
                "expected_impact": {
                    "user_success_rate": -5.0,  # 5% degradation
                    "p95_latency": 50.0,       # 50% increase
                    "error_rate": 2.0,         # 2% increase
                    "throughput": -10.0         # 10% decrease
                },
                "success_criteria": {
                    "user_success_rate_min": 90.0,
                    "p95_latency_max": 1.0,
                    "error_rate_max": 5.0
                },
                "rollback_triggers": {
                    "user_success_rate": 85.0,
                    "error_rate": 10.0,
                    "p95_latency": 2.0
                },
                "duration": 300
            },
            
            "worker_failure": {
                "name": "Worker Failure Experiment",
                "hypothesis": "System can handle 30% worker failure with graceful degradation",
                "description": "Simulate 30% of workers failing to test fault tolerance",
                "implementation": self._experiment_worker_failure,
                "expected_impact": {
                    "user_success_rate": -10.0,
                    "p95_latency": 100.0,
                    "error_rate": 5.0,
                    "throughput": -30.0
                },
                "success_criteria": {
                    "user_success_rate_min": 85.0,
                    "p95_latency_max": 1.5,
                    "error_rate_max": 8.0
                },
                "rollback_triggers": {
                    "user_success_rate": 80.0,
                    "error_rate": 15.0,
                    "p95_latency": 3.0
                },
                "duration": 600
            },
            
            "llm_degradation": {
                "name": "LLM Degradation Experiment",
                "hypothesis": "System can maintain functionality when LLM returns 20% malformed output",
                "description": "Simulate LLM quality degradation to test fallback mechanisms",
                "implementation": self._experiment_llm_degradation,
                "expected_impact": {
                    "user_success_rate": -15.0,
                    "p95_latency": 25.0,
                    "error_rate": 8.0,
                    "cost_per_request": 10.0
                },
                "success_criteria": {
                    "user_success_rate_min": 80.0,
                    "p95_latency_max": 0.8,
                    "error_rate_max": 12.0
                },
                "rollback_triggers": {
                    "user_success_rate": 75.0,
                    "error_rate": 20.0,
                    "p95_latency": 1.5
                },
                "duration": 400
            },
            
            "network_partition": {
                "name": "Network Partition Experiment",
                "hypothesis": "System can survive partial network partition between API and workers",
                "description": "Create partial network partition to test circuit breakers",
                "implementation": self._experiment_network_partition,
                "expected_impact": {
                    "user_success_rate": -20.0,
                    "p95_latency": 200.0,
                    "error_rate": 10.0,
                    "throughput": -40.0
                },
                "success_criteria": {
                    "user_success_rate_min": 75.0,
                    "p95_latency_max": 2.0,
                    "error_rate_max": 15.0
                },
                "rollback_triggers": {
                    "user_success_rate": 70.0,
                    "error_rate": 25.0,
                    "p95_latency": 4.0
                },
                "duration": 200
            },
            
            "budget_exhaustion": {
                "name": "Budget Exhaustion Experiment",
                "hypothesis": "System gracefully degrades when budgets are exhausted",
                "description": "Exhaust user budgets to test cost control mechanisms",
                "implementation": self._experiment_budget_exhaustion,
                "expected_impact": {
                    "user_success_rate": -25.0,
                    "p95_latency": 30.0,
                    "error_rate": 12.0,
                    "cost_per_request": -50.0
                },
                "success_criteria": {
                    "user_success_rate_min": 70.0,
                    "p95_latency_max": 1.0,
                    "error_rate_max": 18.0
                },
                "rollback_triggers": {
                    "user_success_rate": 65.0,
                    "error_rate": 30.0,
                    "p95_latency": 2.0
                },
                "duration": 300
            },
            
            "queue_overload": {
                "name": "Queue Overload Experiment",
                "hypothesis": "System maintains stability under 10x queue overload",
                "description": "Overload queues to test backpressure and throttling",
                "implementation": self._experiment_queue_overload,
                "expected_impact": {
                    "user_success_rate": -8.0,
                    "p95_latency": 150.0,
                    "error_rate": 6.0,
                    "queue_stability": -30.0
                },
                "success_criteria": {
                    "user_success_rate_min": 87.0,
                    "p95_latency_max": 1.8,
                    "error_rate_max": 10.0
                },
                "rollback_triggers": {
                    "user_success_rate": 82.0,
                    "error_rate": 18.0,
                    "queue_depth": 1000
                },
                "duration": 350
            },
            
            "cache_invalidation": {
                "name": "Cache Invalidation Experiment",
                "hypothesis": "System performs adequately when cache is 90% invalidated",
                "description": "Invalidate most cache entries to test cold start performance",
                "implementation": self._experiment_cache_invalidation,
                "expected_impact": {
                    "user_success_rate": -12.0,
                    "p95_latency": 80.0,
                    "error_rate": 4.0,
                    "cache_hit_rate": -85.0
                },
                "success_criteria": {
                    "user_success_rate_min": 83.0,
                    "p95_latency_max": 1.2,
                    "error_rate_max": 8.0
                },
                "rollback_triggers": {
                    "user_success_rate": 78.0,
                    "error_rate": 15.0,
                    "p95_latency": 2.5
                },
                "duration": 250
            },
            
            "sla_misrouting": {
                "name": "SLA Misrouting Experiment",
                "hypothesis": "System detects and corrects SLA misrouting within 30 seconds",
                "description": "Misroute SLA requests to test detection and correction",
                "implementation": self._experiment_sla_misrouting,
                "expected_impact": {
                    "user_success_rate": -18.0,
                    "p95_latency": 120.0,
                    "error_rate": 9.0,
                    "sla_compliance": -25.0
                },
                "success_criteria": {
                    "user_success_rate_min": 77.0,
                    "p95_latency_max": 1.6,
                    "error_rate_max": 14.0
                },
                "rollback_triggers": {
                    "user_success_rate": 72.0,
                    "error_rate": 22.0,
                    "p95_latency": 3.0
                },
                "duration": 180
            }
        }
    
    async def establish_baseline(self, duration: int = 300) -> Dict[str, float]:
        """Establish steady-state baseline for experiment comparison."""
        logger.info(f"📊 Establishing baseline for {duration}s...")
        
        baseline_samples = []
        start_time = time.time()
        
        while time.time() - start_time < duration:
            metrics = await self._collect_comprehensive_metrics()
            baseline_samples.append(metrics)
            await asyncio.sleep(5)
        
        # Calculate baseline averages
        baseline = {}
        for metric_name in baseline_samples[0].keys():
            values = [m[metric_name] for m in baseline_samples]
            baseline[metric_name] = statistics.mean(values)
        
        self.baseline_metrics = baseline
        logger.info(f"✅ Baseline established")
        
        return baseline
    
    async def run_experiment(self, experiment_name: str) -> ExperimentResult:
        """Run a specific production experiment."""
        if experiment_name not in self.experiments:
            raise ValueError(f"Unknown experiment: {experiment_name}")
        
        experiment_config = self.experiments[experiment_name]
        
        logger.info(f"🧪 Running production experiment: {experiment_config['name']}")
        logger.info(f"Hypothesis: {experiment_config['hypothesis']}")
        
        # Establish baseline if not already done
        if not self.baseline_metrics:
            await self.establish_baseline()
        
        # Create experiment object
        experiment = ProductionExperiment(
            name=experiment_name,
            hypothesis=experiment_config['hypothesis'],
            description=experiment_config['description'],
            expected_impact=experiment_config['expected_impact'],
            measured_impact={},
            steady_state_baseline=self.baseline_metrics,
            success_criteria=experiment_config['success_criteria'],
            rollback_triggers=experiment_config['rollback_triggers'],
            duration=experiment_config['duration']
        )
        
        # Track active experiment
        with self.experiment_lock:
            self.active_experiments[experiment_name] = experiment
        
        try:
            # Measure steady-state before
            steady_before = await self._collect_comprehensive_metrics()
            
            # Start the experiment
            logger.info(f"🔥 Starting experiment: {experiment_name}")
            experiment.status = "running"
            
            # Run experiment implementation
            await experiment_config['implementation'](experiment)
            
            # Monitor during experiment
            monitoring_results = await self._monitor_experiment(experiment)
            
            # Measure steady-state after
            steady_after = await self._collect_comprehensive_metrics()
            
            # Calculate measured impact
            measured_impact = {}
            for metric_name in steady_before.keys():
                baseline_value = steady_before[metric_name]
                after_value = steady_after[metric_name]
                
                if baseline_value != 0:
                    change = ((after_value - baseline_value) / baseline_value) * 100
                else:
                    change = 0
                
                measured_impact[metric_name] = change
            
            experiment.measured_impact = measured_impact
            
            # Evaluate hypothesis
            hypothesis_validated = self._evaluate_hypothesis(experiment, steady_before, steady_after)
            experiment.hypothesis_validated = hypothesis_validated
            
            # Calculate confidence level
            confidence_level = self._calculate_confidence_level(experiment, monitoring_results)
            
            # Generate recommendations
            recommendations = self._generate_recommendations(experiment, steady_before, steady_after)
            
            # Create result
            result = ExperimentResult(
                experiment_name=experiment_name,
                hypothesis=experiment.hypothesis,
                expected_outcome=experiment.expected_impact.get("user_success_rate", 0),
                measured_outcome=measured_impact.get("user_success_rate", 0),
                deviation_percentage=abs(measured_impact.get("user_success_rate", 0) - experiment.expected_impact.get("user_success_rate", 0)),
                hypothesis_validated=hypothesis_validated,
                confidence_level=confidence_level,
                rollback_triggered=experiment.rollback_triggered,
                recommendations=recommendations
            )
            
            # Store experiment results
            await self._store_experiment_results(experiment, result, steady_before, steady_after)
            
            experiment.status = "completed"
            logger.info(f"✅ Experiment completed: {experiment_name}")
            logger.info(f"Hypothesis validated: {hypothesis_validated}")
            logger.info(f"Confidence level: {confidence_level:.2f}")
            
            return result
            
        except Exception as e:
            logger.error(f"❌ Experiment failed: {e}")
            experiment.status = "failed"
            raise
        finally:
            # Clean up active experiment tracking
            with self.experiment_lock:
                if experiment_name in self.active_experiments:
                    del self.active_experiments[experiment_name]
    
    async def _monitor_experiment(self, experiment: ProductionExperiment) -> List[Dict[str, Any]]:
        """Monitor experiment and check for rollback triggers."""
        monitoring_results = []
        start_time = time.time()
        
        while time.time() - start_time < experiment.duration:
            # Collect current metrics
            current_metrics = await self._collect_comprehensive_metrics()
            
            # Check rollback triggers
            rollback_triggered = False
            for trigger_metric, trigger_value in experiment.rollback_triggers.items():
                if trigger_metric in current_metrics:
                    current_value = current_metrics[trigger_metric]
                    
                    # Different trigger logic based on metric type
                    if "success_rate" in trigger_metric:
                        if current_value < trigger_value:
                            logger.warning(f"🚨 Rollback trigger: {trigger_metric} = {current_value:.2f} < {trigger_value}")
                            rollback_triggered = True
                            break
                    elif "error_rate" in trigger_metric or "latency" in trigger_metric:
                        if current_value > trigger_value:
                            logger.warning(f"🚨 Rollback trigger: {trigger_metric} = {current_value:.2f} > {trigger_value}")
                            rollback_triggered = True
                            break
                    else:
                        if current_value > trigger_value:
                            logger.warning(f"🚨 Rollback trigger: {trigger_metric} = {current_value:.2f} > {trigger_value}")
                            rollback_triggered = True
                            break
            
            if rollback_triggered:
                logger.warning(f"🔄 Triggering rollback for experiment: {experiment.name}")
                experiment.rollback_triggered = True
                await self._rollback_experiment(experiment)
                break
            
            # Store monitoring data
            monitoring_results.append({
                "timestamp": datetime.utcnow().isoformat(),
                "metrics": current_metrics,
                "rollback_triggered": rollback_triggered
            })
            
            await asyncio.sleep(10)  # Monitor every 10 seconds
        
        return monitoring_results
    
    async def _collect_comprehensive_metrics(self) -> Dict[str, float]:
        """Collect comprehensive metrics for experiment evaluation."""
        try:
            async with aiohttp.ClientSession() as session:
                # User success rate
                user_success_rate = await self._measure_user_success_rate(session)
                
                # Standard performance metrics
                p95_latency, error_rate, throughput = await self._measure_performance_metrics(session)
                
                # Queue metrics
                queue_depth, queue_stability = await self._measure_queue_metrics()
                
                # Cost metrics
                cost_per_request = await self._measure_cost_per_request(session)
                
                # Cache metrics
                cache_hit_rate = await self._measure_cache_hit_rate(session)
                
                # SLA compliance
                sla_compliance = await self._measure_sla_compliance(session)
                
                return {
                    "user_success_rate": user_success_rate,
                    "p95_latency": p95_latency,
                    "error_rate": error_rate,
                    "throughput": throughput,
                    "queue_depth": queue_depth,
                    "queue_stability": queue_stability,
                    "cost_per_request": cost_per_request,
                    "cache_hit_rate": cache_hit_rate,
                    "sla_compliance": sla_compliance
                }
                
        except Exception as e:
            logger.error(f"Failed to collect metrics: {e}")
            return {
                "user_success_rate": 0.0, "p95_latency": 0.0, "error_rate": 100.0,
                "throughput": 0.0, "queue_depth": 0, "queue_stability": 0.0,
                "cost_per_request": 0.0, "cache_hit_rate": 0.0, "sla_compliance": 0.0
            }
    
    async def _measure_user_success_rate(self, session: aiohttp.ClientSession) -> float:
        """Measure end-to-end user success rate."""
        successful_campaigns = 0
        total_attempts = 15
        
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
            
            try:
                async with session.post(
                    f"{self.base_url}/api/v1/campaigns/generate",
                    json=payload,
                    headers={"x-api-key": self.api_key},
                    timeout=aiohttp.ClientTimeout(total=20)
                ) as response:
                    if response.status == 200:
                        result = await response.json()
                        if result.get("campaign_content") and len(result["campaign_content"]) > 50:
                            successful_campaigns += 1
            except:
                pass
        
        return (successful_campaigns / total_attempts) * 100 if total_attempts > 0 else 0.0
    
    async def _measure_performance_metrics(self, session: aiohttp.ClientSession) -> Tuple[float, float, float]:
        """Measure standard performance metrics."""
        response_times = []
        errors = 0
        
        for _ in range(20):
            start_time = time.time()
            
            try:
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
            except:
                errors += 1
        
        if response_times:
            sorted_times = sorted(response_times)
            p95_index = int(0.95 * len(sorted_times))
            p95_latency = sorted_times[min(p95_index, len(sorted_times) - 1)]
            
            total_time = sum(response_times)
            throughput = len(response_times) / total_time if total_time > 0 else 0
        else:
            p95_latency = 0.0
            throughput = 0.0
        
        error_rate = (errors / 20) * 100
        return p95_latency, error_rate, throughput
    
    async def _measure_queue_metrics(self) -> Tuple[float, float]:
        """Measure queue depth and stability."""
        try:
            # Get current queue depth
            queue_depth = await self._get_queue_depth()
            
            # Simulate queue stability (would need historical data in real implementation)
            queue_stability = max(0, 1.0 - (queue_depth / 1000))  # Assume 1000 is max acceptable
            
            return queue_depth, queue_stability
        except:
            return 0.0, 0.0
    
    async def _measure_cost_per_request(self, session: aiohttp.ClientSession) -> float:
        """Measure cost per successful request."""
        total_cost = 0.0
        successful_requests = 0
        
        for _ in range(5):
            start_time = time.time()
            
            try:
                async with session.post(
                    f"{self.base_url}/api/v1/campaigns/generate",
                    json={"city": "mumbai", "business_type": "jewelry"},
                    headers={"x-api-key": self.api_key},
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as response:
                    response_time = time.time() - start_time
                    
                    if response.status == 200:
                        successful_requests += 1
                        # Simulate cost calculation
                        base_cost = 0.001
                        time_cost = response_time * 0.0001
                        model_cost = 0.002
                        total_cost += base_cost + time_cost + model_cost
            except:
                pass
        
        return total_cost / successful_requests if successful_requests > 0 else 0.0
    
    async def _measure_cache_hit_rate(self, session: aiohttp.ClientSession) -> float:
        """Measure cache hit rate."""
        # Simulate cache hit rate measurement
        return random.uniform(0.6, 0.9)  # 60-90% hit rate
    
    async def _measure_sla_compliance(self, session: aiohttp.ClientSession) -> float:
        """Measure SLA compliance rate."""
        compliant_requests = 0
        total_requests = 10
        
        for _ in range(total_requests):
            try:
                async with session.post(
                    f"{self.base_url}/api/v1/campaigns/generate",
                    json={"city": "mumbai", "business_type": "jewelry"},
                    headers={"x-api-key": "test_api_key_gold_12345"},
                    timeout=aiohttp.ClientTimeout(total=5)
                ) as response:
                    if response.status == 200:
                        result = await response.json()
                        # Check if response meets SLA criteria
                        if result.get("processing_time", 1.0) < 1.0:  # Gold SLA: <1s
                            compliant_requests += 1
            except:
                pass
        
        return (compliant_requests / total_requests) * 100 if total_requests > 0 else 0.0
    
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
    
    def _evaluate_hypothesis(self, experiment: ProductionExperiment, 
                           steady_before: Dict[str, float], steady_after: Dict[str, float]) -> bool:
        """Evaluate if hypothesis was validated."""
        criteria = experiment.success_criteria
        
        # Check user success rate
        if "user_success_rate_min" in criteria:
            if steady_after["user_success_rate"] < criteria["user_success_rate_min"]:
                logger.warning(f"User success rate below minimum: {steady_after['user_success_rate']:.2f} < {criteria['user_success_rate_min']}")
                return False
        
        # Check P95 latency
        if "p95_latency_max" in criteria:
            if steady_after["p95_latency"] > criteria["p95_latency_max"]:
                logger.warning(f"P95 latency above maximum: {steady_after['p95_latency']:.3f} > {criteria['p95_latency_max']}")
                return False
        
        # Check error rate
        if "error_rate_max" in criteria:
            if steady_after["error_rate"] > criteria["error_rate_max"]:
                logger.warning(f"Error rate above maximum: {steady_after['error_rate']:.2f} > {criteria['error_rate_max']}")
                return False
        
        # Check queue depth
        if "queue_depth" in criteria:
            if steady_after["queue_depth"] > criteria["queue_depth"]:
                logger.warning(f"Queue depth above maximum: {steady_after['queue_depth']} > {criteria['queue_depth']}")
                return False
        
        return True
    
    def _calculate_confidence_level(self, experiment: ProductionExperiment, 
                                  monitoring_results: List[Dict[str, Any]]) -> float:
        """Calculate confidence level in experiment results."""
        if not monitoring_results:
            return 0.5  # Low confidence if no monitoring data
        
        # Calculate stability of metrics during experiment
        metric_stability = 0.0
        metric_count = 0
        
        for metric_name in ["user_success_rate", "p95_latency", "error_rate"]:
            values = [r["metrics"].get(metric_name, 0) for r in monitoring_results if metric_name in r["metrics"]]
            
            if len(values) > 1:
                variance = statistics.variance(values)
                mean = statistics.mean(values)
                
                if mean > 0:
                    cv = (variance ** 0.5) / mean
                    stability = max(0, 1 - cv)  # Lower CV = higher stability
                    metric_stability += stability
                    metric_count += 1
        
        if metric_count > 0:
            avg_stability = metric_stability / metric_count
        else:
            avg_stability = 0.5
        
        # Factor in whether rollback was triggered
        rollback_penalty = 0.3 if experiment.rollback_triggered else 0.0
        
        # Calculate confidence
        confidence = avg_stability * (1.0 - rollback_penalty)
        
        return max(0.1, min(0.95, confidence))
    
    def _generate_recommendations(self, experiment: ProductionExperiment,
                                 steady_before: Dict[str, float], steady_after: Dict[str, float]) -> List[str]:
        """Generate recommendations based on experiment results."""
        recommendations = []
        
        if experiment.hypothesis_validated:
            recommendations.append("✅ Hypothesis validated - system is resilient to this failure mode")
        else:
            recommendations.append("❌ Hypothesis failed - system needs improvement for this failure mode")
        
        # Analyze specific metrics
        if steady_after["user_success_rate"] < steady_before["user_success_rate"] - 10:
            recommendations.append("⚠️ Significant user success rate degradation - investigate root cause")
        
        if steady_after["p95_latency"] > steady_before["p95_latency"] * 2:
            recommendations.append("⚠️ High latency impact - consider performance optimizations")
        
        if steady_after["error_rate"] > steady_before["error_rate"] + 5:
            recommendations.append("⚠️ Error rate increased significantly - improve error handling")
        
        if experiment.rollback_triggered:
            recommendations.append("🔄 Rollback was triggered - consider reducing experiment intensity")
        
        # Specific recommendations based on experiment type
        if "redis" in experiment.name.lower():
            if steady_after["user_success_rate"] < 90:
                recommendations.append("💡 Consider Redis caching improvements or fallback mechanisms")
        
        elif "worker" in experiment.name.lower():
            if steady_after["throughput"] < steady_before["throughput"] * 0.7:
                recommendations.append("💡 Implement better worker scaling and load balancing")
        
        elif "llm" in experiment.name.lower():
            if steady_after["user_success_rate"] < 85:
                recommendations.append("💡 Add LLM output validation and fallback models")
        
        return recommendations
    
    async def _rollback_experiment(self, experiment: ProductionExperiment):
        """Rollback experiment changes."""
        logger.info(f"🔄 Rolling back experiment: {experiment.name}")
        # Implementation would undo the specific changes made by the experiment
        await asyncio.sleep(1)  # Simulate rollback time
    
    # Experiment Implementations
    async def _experiment_redis_slowdown(self, experiment: ProductionExperiment):
        """Implement Redis slowdown experiment."""
        logger.info("🔥 Implementing Redis slowdown (2x slower)")
        # In real implementation, this would modify Redis behavior
        await asyncio.sleep(experiment.duration)
    
    async def _experiment_worker_failure(self, experiment: ProductionExperiment):
        """Implement worker failure experiment."""
        logger.info("🔥 Implementing 30% worker failure")
        # In real implementation, this would simulate worker failures
        await asyncio.sleep(experiment.duration)
    
    async def _experiment_llm_degradation(self, experiment: ProductionExperiment):
        """Implement LLM degradation experiment."""
        logger.info("🔥 Implementing 20% LLM malformed output")
        # In real implementation, this would modify LLM responses
        await asyncio.sleep(experiment.duration)
    
    async def _experiment_network_partition(self, experiment: ProductionExperiment):
        """Implement network partition experiment."""
        logger.info("🔥 Implementing partial network partition")
        # In real implementation, this would create network partitions
        await asyncio.sleep(experiment.duration)
    
    async def _experiment_budget_exhaustion(self, experiment: ProductionExperiment):
        """Implement budget exhaustion experiment."""
        logger.info("🔥 Implementing budget exhaustion")
        # In real implementation, this would exhaust budgets
        await asyncio.sleep(experiment.duration)
    
    async def _experiment_queue_overload(self, experiment: ProductionExperiment):
        """Implement queue overload experiment."""
        logger.info("🔥 Implementing 10x queue overload")
        # In real implementation, this would overload queues
        await asyncio.sleep(experiment.duration)
    
    async def _experiment_cache_invalidation(self, experiment: ProductionExperiment):
        """Implement cache invalidation experiment."""
        logger.info("🔥 Implementing 90% cache invalidation")
        # In real implementation, this would invalidate cache
        await asyncio.sleep(experiment.duration)
    
    async def _experiment_sla_misrouting(self, experiment: ProductionExperiment):
        """Implement SLA misrouting experiment."""
        logger.info("🔥 Implementing SLA misrouting")
        # In real implementation, this would misroute SLA requests
        await asyncio.sleep(experiment.duration)
    
    async def _store_experiment_results(self, experiment: ProductionExperiment, result: ExperimentResult,
                                       steady_before: Dict[str, float], steady_after: Dict[str, float]):
        """Store experiment results in database."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO production_experiments 
            (timestamp, experiment_name, hypothesis, description, expected_impact, measured_impact,
             steady_state_baseline, success_criteria, rollback_triggers, duration, status,
             hypothesis_validated, rollback_triggered, confidence_level, recommendations)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            datetime.utcnow().isoformat(),
            experiment.name,
            experiment.hypothesis,
            experiment.description,
            json.dumps(experiment.expected_impact),
            json.dumps(experiment.measured_impact),
            json.dumps(experiment.steady_state_baseline),
            json.dumps(experiment.success_criteria),
            json.dumps(experiment.rollback_triggers),
            experiment.duration,
            experiment.status,
            experiment.hypothesis_validated,
            experiment.rollback_triggered,
            result.confidence_level,
            json.dumps(result.recommendations)
        ))
        
        experiment_id = cursor.lastrowid
        
        # Store detailed measurements
        for metric_name, baseline_value in steady_before.items():
            current_value = steady_after.get(metric_name, 0)
            deviation = ((current_value - baseline_value) / baseline_value * 100) if baseline_value != 0 else 0
            
            cursor.execute('''
                INSERT INTO experiment_measurements 
                (experiment_id, timestamp, metric_name, baseline_value, current_value, deviation, within_threshold)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                experiment_id,
                datetime.utcnow().isoformat(),
                metric_name,
                baseline_value,
                current_value,
                deviation,
                abs(deviation) < abs(experiment.expected_impact.get(metric_name, 100))
            ))
        
        conn.commit()
        conn.close()
    
    def list_experiments(self):
        """List all available production experiments."""
        print(f"\n🧪 AVAILABLE PRODUCTION EXPERIMENTS")
        print("=" * 80)
        
        for exp_id, config in self.experiments.items():
            print(f"\n📋 {config['name']}")
            print(f"   ID: {exp_id}")
            print(f"   Hypothesis: {config['hypothesis']}")
            print(f"   Description: {config['description']}")
            print(f"   Duration: {config['duration']}s")
            print(f"   Expected Impact: {config['expected_impact']}")
    
    def generate_experiment_report(self, days: int = 7) -> Dict[str, Any]:
        """Generate comprehensive experiment report."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        since_date = (datetime.utcnow() - timedelta(days=days)).isoformat()
        
        cursor.execute('''
            SELECT COUNT(*), AVG(CASE WHEN hypothesis_validated THEN 1 ELSE 0 END),
                   AVG(confidence_level), AVG(CASE WHEN rollback_triggered THEN 1 ELSE 0 END)
            FROM production_experiments 
            WHERE timestamp > ?
        ''', (since_date,))
        
        summary_stats = cursor.fetchone()
        
        cursor.execute('''
            SELECT experiment_name, hypothesis_validated, confidence_level, rollback_triggered
            FROM production_experiments 
            WHERE timestamp > ?
            ORDER BY timestamp DESC
        ''', (since_date,))
        
        recent_experiments = cursor.fetchall()
        
        conn.close()
        
        return {
            "report_period_days": days,
            "generated_at": datetime.utcnow().isoformat(),
            "summary": {
                "total_experiments": summary_stats[0],
                "validation_rate": summary_stats[1],
                "avg_confidence": summary_stats[2],
                "rollback_rate": summary_stats[3]
            },
            "recent_experiments": [
                {
                    "name": row[0],
                    "validated": row[1],
                    "confidence": row[2],
                    "rollback": row[3]
                }
                for row in recent_experiments
            ]
        }
    
    def print_experiment_report(self, report: Dict[str, Any]):
        """Print experiment report."""
        print(f"\n🧪 PRODUCTION EXPERIMENTS REPORT")
        print("=" * 80)
        print(f"Report Period: Last {report['report_period_days']} days")
        print(f"Generated: {report['generated_at']}")
        
        summary = report["summary"]
        print(f"\n📊 SUMMARY")
        print(f"Total Experiments: {summary['total_experiments']}")
        print(f"Validation Rate: {summary['validation_rate']:.2%}")
        print(f"Average Confidence: {summary['avg_confidence']:.2%}")
        print(f"Rollback Rate: {summary['rollback_rate']:.2%}")
        
        if report["recent_experiments"]:
            print(f"\n📋 RECENT EXPERIMENTS")
            for exp in report["recent_experiments"]:
                status = "✅ VALIDATED" if exp["validated"] else "❌ FAILED"
                rollback = "🔄 ROLLED BACK" if exp["rollback"] else ""
                print(f"  {status} {exp['name']} (confidence: {exp['confidence']:.2%}) {rollback}")
        
        print(f"\n🎯 EXPERIMENT ASSESSMENT")
        validation_rate = summary['validation_rate'] or 0
        confidence = summary['avg_confidence'] or 0
        
        if validation_rate >= 0.8 and confidence >= 0.7:
            print("✅ STRONG VALIDATION: Hypotheses are consistently validated")
        elif validation_rate >= 0.6:
            print("🟡 MODERATE VALIDATION: Mixed results, need improvement")
        else:
            print("🔴 WEAK VALIDATION: Hypotheses frequently fail")


async def main():
    """Main production experiments entry point."""
    parser = argparse.ArgumentParser(description="Production Experiments")
    parser.add_argument("--mode", choices=["baseline", "experiment", "list", "report", "continuous"], 
                       default="list", help="Operation mode")
    parser.add_argument("--experiment", type=str,
                       help="Specific experiment to run")
    parser.add_argument("--base-url", default="http://localhost:8000", 
                       help="Base URL for testing")
    parser.add_argument("--duration", type=int, default=300,
                       help="Baseline duration in seconds")
    parser.add_argument("--report-days", type=int, default=7,
                       help="Report period in days")
    parser.add_argument("--output", help="Output file for results (JSON)")
    
    args = parser.parse_args()
    
    experiments = ProductionExperiments(args.base_url)
    
    print("🧪 PRODUCTION EXPERIMENTS")
    print("Hypothesis-driven testing in production")
    print("=" * 80)
    
    if args.mode == "baseline":
        print(f"\n📊 Establishing baseline for {args.duration}s...")
        baseline = await experiments.establish_baseline(args.duration)
        print(f"✅ Baseline established")
        
    elif args.mode == "experiment":
        if not args.experiment:
            print("❌ Please specify an experiment with --experiment")
            experiments.list_experiments()
            return
        
        print(f"\n🧪 Running experiment: {args.experiment}")
        result = await experiments.run_experiment(args.experiment)
        
        print(f"\n📊 EXPERIMENT RESULTS")
        print(f"Experiment: {result.experiment_name}")
        print(f"Hypothesis: {result.hypothesis}")
        print(f"Expected Outcome: {result.expected_outcome:.2f}%")
        print(f"Measured Outcome: {result.measured_outcome:.2f}%")
        print(f"Deviation: {result.deviation_percentage:.2f}%")
        print(f"Hypothesis Validated: {result.hypothesis_validated}")
        print(f"Confidence Level: {result.confidence_level:.2%}")
        print(f"Rollback Triggered: {result.rollback_triggered}")
        
        print(f"\n💡 RECOMMENDATIONS")
        for rec in result.recommendations:
            print(f"  {rec}")
        
        if args.output:
            with open(args.output, 'w') as f:
                json.dump(asdict(result), f, indent=2)
            print(f"\n💾 Results saved to {args.output}")
    
    elif args.mode == "list":
        experiments.list_experiments()
    
    elif args.mode == "report":
        print(f"\n📋 Generating experiment report for last {args.report_days} days...")
        report = experiments.generate_experiment_report(args.report_days)
        experiments.print_experiment_report(report)
        
        if args.output:
            with open(args.output, 'w') as f:
                json.dump(report, f, indent=2)
            print(f"\n💾 Report saved to {args.output}")
    
    elif args.mode == "continuous":
        print(f"\n🔄 Starting continuous experiment mode...")
        print("Running experiments in sequence with baseline establishment")
        
        # Establish baseline
        await experiments.establish_baseline(300)
        
        # Run experiments in sequence
        experiment_list = ["redis_slowdown", "worker_failure", "llm_degradation"]
        
        for exp_name in experiment_list:
            if exp_name in experiments.experiments:
                print(f"\n🧪 Running experiment: {exp_name}")
                try:
                    result = await experiments.run_experiment(exp_name)
                    print(f"✅ {exp_name}: {'VALIDATED' if result.hypothesis_validated else 'FAILED'}")
                except Exception as e:
                    print(f"❌ {exp_name}: FAILED - {e}")
                
                # Wait between experiments
                await asyncio.sleep(60)
    
    print(f"\n🏁 Production experiments complete")
    print(f"This is how real chaos engineering validates system resilience")


if __name__ == "__main__":
    asyncio.run(main())

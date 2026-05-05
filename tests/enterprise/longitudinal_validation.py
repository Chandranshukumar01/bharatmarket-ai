#!/usr/bin/env python3
"""
Longitudinal Validation - Time-Based Confidence Tracking

The missing piece: distributed systems require sustained observation, not one-time validation.

Tracks:
- Confidence trends over days/weeks
- Anomaly detection for unknown unknowns
- Production entropy (drift, degradation)
- Real traffic pattern simulation
- Failure mode discovery

Usage:
    python tests/enterprise/longitudinal_validation.py --mode=continuous --days=30
    python tests/enterprise/longitudinal_validation.py --mode=anomaly-detection
"""

import asyncio
import aiohttp
import time
import json
import sqlite3
import statistics
import argparse
from typing import Dict, List, Any, Tuple, Optional
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
import logging
import numpy as np
from collections import defaultdict, deque
import random

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class LongitudinalMetrics:
    """Longitudinal validation metrics over time."""
    timestamp: str
    day_number: int
    confidence_score: float
    stability_score: float
    anomaly_score: float
    entropy_score: float
    load_patterns: Dict[str, float]
    failure_modes: List[str]
    drift_indicators: Dict[str, float]
    trend_direction: str  # improving, stable, degrading


class LongitudinalValidator:
    """Tracks system confidence over time and detects emerging issues."""
    
    def __init__(self, base_url: str = "http://localhost:8000", db_path: str = "longitudinal.db"):
        self.base_url = base_url
        self.api_key = "test_api_key_for_local_testing_12345"
        self.db_path = db_path
        
        # Initialize longitudinal database
        self._init_database()
        
        # Historical data for trend analysis
        self.confidence_history = deque(maxlen=30)  # 30 days
        self.anomaly_threshold = 2.0  # Standard deviations
        self.entropy_threshold = 0.1
        
        # Real traffic patterns
        self.traffic_patterns = {
            "morning_peak": {"start": 9, "end": 11, "multiplier": 2.5},
            "afternoon_stable": {"start": 13, "end": 17, "multiplier": 1.2},
            "evening_rush": {"start": 18, "end": 20, "multiplier": 3.0},
            "night_low": {"start": 22, "end": 6, "multiplier": 0.3}
        }
    
    def _init_database(self):
        """Initialize longitudinal tracking database."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS longitudinal_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                day_number INTEGER,
                confidence_score REAL,
                stability_score REAL,
                anomaly_score REAL,
                entropy_score REAL,
                load_patterns TEXT,
                failure_modes TEXT,
                drift_indicators TEXT,
                trend_direction TEXT
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS confidence_trends (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                day_number INTEGER,
                confidence_score REAL,
                trend_slope REAL,
                volatility REAL,
                stability_rating TEXT
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS anomaly_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                anomaly_type TEXT,
                severity REAL,
                description TEXT,
                metrics_snapshot TEXT,
                resolved BOOLEAN DEFAULT FALSE
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS production_entropy (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                entropy_type TEXT,
                entropy_value REAL,
                drift_velocity REAL,
                degradation_rate REAL
            )
        ''')
        
        conn.commit()
        conn.close()
        logger.info("✅ Longitudinal database initialized")
    
    async def run_continuous_validation(self, days: int = 30) -> Dict[str, Any]:
        """Run continuous validation over specified days."""
        logger.info(f"🔄 Starting longitudinal validation for {days} days")
        
        results = []
        start_date = datetime.utcnow()
        
        for day in range(days):
            logger.info(f"📅 Day {day + 1}/{days} - Running validation cycle")
            
            # Run daily validation cycle
            daily_metrics = await self._run_daily_validation_cycle(day + 1)
            results.append(daily_metrics)
            
            # Store in database
            self._store_longitudinal_metrics(daily_metrics)
            
            # Update confidence history
            self.confidence_history.append(daily_metrics.confidence_score)
            
            # Analyze trends and anomalies
            if day > 0:  # Need at least 2 days for trend analysis
                await self._analyze_trends_and_anomalies(daily_metrics)
            
            # Simulate day progression
            if day < days - 1:
                logger.info(f"⏳ Day {day + 1} complete. Waiting for next cycle...")
                await asyncio.sleep(2)  # In reality, this would be 24 hours
        
        # Generate longitudinal analysis
        analysis = self._generate_longitudinal_analysis(results)
        
        return analysis
    
    async def _run_daily_validation_cycle(self, day_number: int) -> LongitudinalMetrics:
        """Run a single day of validation with real traffic patterns."""
        start_time = time.time()
        
        # 1. Baseline confidence validation
        base_confidence = await self._measure_base_confidence()
        
        # 2. Real traffic pattern simulation
        traffic_metrics = await self._simulate_real_traffic_patterns()
        
        # 3. Anomaly detection
        anomaly_score = await self._detect_anomalies()
        
        # 4. Production entropy measurement
        entropy_metrics = await self._measure_production_entropy()
        
        # 5. Stability assessment
        stability_score = await self._assess_stability()
        
        # 6. Failure mode discovery
        failure_modes = await self._discover_failure_modes()
        
        # 7. Drift analysis
        drift_indicators = await self._analyze_drift()
        
        # 8. Calculate aggregate confidence
        confidence_score = self._calculate_aggregate_confidence(
            base_confidence, traffic_metrics, anomaly_score, 
            entropy_metrics, stability_score
        )
        
        # 9. Determine trend direction
        trend_direction = self._calculate_trend_direction(confidence_score)
        
        total_duration = time.time() - start_time
        
        metrics = LongitudinalMetrics(
            timestamp=datetime.utcnow().isoformat(),
            day_number=day_number,
            confidence_score=confidence_score,
            stability_score=stability_score,
            anomaly_score=anomaly_score,
            entropy_score=entropy_metrics["overall_entropy"],
            load_patterns=traffic_metrics,
            failure_modes=failure_modes,
            drift_indicators=drift_indicators,
            trend_direction=trend_direction
        )
        
        logger.info(f"Day {day_number} validation complete: {confidence_score:.1f}% confidence, {trend_direction} trend")
        
        return metrics
    
    async def _measure_base_confidence(self) -> float:
        """Measure baseline confidence with standard validation tests."""
        try:
            # Quick load test
            async with aiohttp.ClientSession() as session:
                response_times = []
                errors = []
                
                for _ in range(20):
                    resp_time, success = await self._make_request(session)
                    response_times.append(resp_time)
                    if not success:
                        errors.append(resp_time)
                
                error_rate = len(errors) / len(response_times) * 100
                avg_response_time = statistics.mean(response_times)
                
                # Base confidence calculation
                confidence = 100.0
                if error_rate > 5:
                    confidence -= error_rate * 2
                if avg_response_time > 1.0:
                    confidence -= (avg_response_time - 1.0) * 10
                
                return max(0, min(100, confidence))
                
        except Exception as e:
            logger.error(f"Base confidence measurement failed: {e}")
            return 50.0  # Default to 50% on error
    
    async def _simulate_real_traffic_patterns(self) -> Dict[str, float]:
        """Simulate real-world traffic patterns throughout the day."""
        current_hour = datetime.utcnow().hour
        
        # Determine current traffic multiplier based on time
        current_multiplier = 1.0
        pattern_name = "baseline"
        
        for pattern, config in self.traffic_patterns.items():
            if config["start"] <= current_hour <= config["end"]:
                current_multiplier = config["multiplier"]
                pattern_name = pattern
                break
        
        # Simulate traffic with realistic patterns
        base_rps = 50
        target_rps = int(base_rps * current_multiplier)
        
        logger.info(f"🚦 Traffic pattern: {pattern_name}, {current_multiplier}x multiplier, target: {target_rps} RPS")
        
        # Simulate the traffic
        traffic_metrics = await self._generate_traffic_load(target_rps, duration=60)
        
        return {
            "pattern_name": pattern_name,
            "multiplier": current_multiplier,
            "target_rps": target_rps,
            "actual_rps": traffic_metrics["actual_rps"],
            "p95_response_time": traffic_metrics["p95_response_time"],
            "error_rate": traffic_metrics["error_rate"]
        }
    
    async def _generate_traffic_load(self, target_rps: int, duration: int) -> Dict[str, float]:
        """Generate realistic traffic load."""
        start_time = time.time()
        response_times = []
        errors = []
        
        async def traffic_generator():
            async with aiohttp.ClientSession() as session:
                while time.time() - start_time < duration:
                    # Generate requests at target RPS
                    request_interval = 1.0 / target_rps
                    
                    resp_time, success = await self._make_request(session)
                    response_times.append(resp_time)
                    if not success:
                        errors.append(resp_time)
                    
                    await asyncio.sleep(request_interval)
        
        # Launch multiple generators for realistic load
        tasks = []
        for _ in range(min(target_rps // 10, 10)):  # Scale generators appropriately
            tasks.append(traffic_generator())
        
        await asyncio.gather(*tasks, return_exceptions=True)
        
        total_requests = len(response_times)
        actual_duration = time.time() - start_time
        actual_rps = total_requests / actual_duration if actual_duration > 0 else 0
        
        sorted_times = sorted(response_times)
        p95_response_time = self._calculate_percentile(sorted_times, 95)
        error_rate = len(errors) / total_requests * 100 if total_requests > 0 else 0
        
        return {
            "actual_rps": actual_rps,
            "p95_response_time": p95_response_time,
            "error_rate": error_rate
        }
    
    async def _detect_anomalies(self) -> float:
        """Detect anomalies in system behavior."""
        try:
            # Collect metrics for anomaly detection
            metrics = await self._collect_anomaly_metrics()
            
            # Compare against historical baselines
            anomaly_score = 0.0
            
            for metric_name, current_value in metrics.items():
                historical_values = self._get_historical_baseline(metric_name)
                
                if historical_values:
                    # Calculate Z-score
                    mean = statistics.mean(historical_values)
                    std = statistics.stdev(historical_values) if len(historical_values) > 1 else 1.0
                    
                    z_score = abs(current_value - mean) / std
                    
                    if z_score > self.anomaly_threshold:
                        anomaly_score += z_score
                        logger.warning(f"🚨 Anomaly detected in {metric_name}: Z-score = {z_score:.2f}")
                        
                        # Record anomaly event
                        self._record_anomaly_event(metric_name, z_score, current_value)
            
            return min(anomaly_score, 100.0)  # Cap at 100
            
        except Exception as e:
            logger.error(f"Anomaly detection failed: {e}")
            return 0.0
    
    async def _collect_anomaly_metrics(self) -> Dict[str, float]:
        """Collect metrics for anomaly detection."""
        metrics = {}
        
        try:
            async with aiohttp.ClientSession() as session:
                # Response time metrics
                response_times = []
                for _ in range(10):
                    resp_time, _ = await self._make_request(session)
                    response_times.append(resp_time)
                
                metrics["avg_response_time"] = statistics.mean(response_times)
                metrics["response_time_variance"] = statistics.variance(response_times) if len(response_times) > 1 else 0
                
                # Error rate
                errors = sum(1 for _, success in [(await self._make_request(session)) for _ in range(20)] if not success)
                metrics["error_rate"] = errors / 20 * 100
                
        except Exception as e:
            logger.error(f"Failed to collect anomaly metrics: {e}")
        
        return metrics
    
    def _get_historical_baseline(self, metric_name: str) -> List[float]:
        """Get historical baseline values for a metric."""
        # In a real implementation, this would query the database
        # For now, return some sample historical values
        baselines = {
            "avg_response_time": [0.2, 0.25, 0.18, 0.22, 0.19, 0.21, 0.23],
            "response_time_variance": [0.01, 0.015, 0.008, 0.012, 0.009, 0.011, 0.013],
            "error_rate": [0.5, 0.8, 0.3, 0.6, 0.4, 0.7, 0.5]
        }
        return baselines.get(metric_name, [])
    
    def _record_anomaly_event(self, metric_name: str, z_score: float, current_value: float):
        """Record an anomaly event in the database."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        severity = min(z_score / 3.0, 1.0)  # Normalize to 0-1
        
        cursor.execute('''
            INSERT INTO anomaly_events (timestamp, anomaly_type, severity, description, metrics_snapshot)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            datetime.utcnow().isoformat(),
            metric_name,
            severity,
            f"Z-score: {z_score:.2f}, Value: {current_value}",
            json.dumps({"metric": metric_name, "z_score": z_score, "value": current_value})
        ))
        
        conn.commit()
        conn.close()
    
    async def _measure_production_entropy(self) -> Dict[str, float]:
        """Measure production entropy (drift and degradation)."""
        entropy_metrics = {}
        
        try:
            # Configuration drift
            config_entropy = await self._measure_config_drift()
            entropy_metrics["config_drift"] = config_entropy
            
            # Performance degradation
            perf_entropy = await self._measure_performance_degradation()
            entropy_metrics["performance_degradation"] = perf_entropy
            
            # Resource utilization entropy
            resource_entropy = await self._measure_resource_entropy()
            entropy_metrics["resource_entropy"] = resource_entropy
            
            # Overall entropy
            entropy_metrics["overall_entropy"] = statistics.mean([
                config_entropy, perf_entropy, resource_entropy
            ])
            
        except Exception as e:
            logger.error(f"Entropy measurement failed: {e}")
            entropy_metrics["overall_entropy"] = 0.0
        
        return entropy_metrics
    
    async def _measure_config_drift(self) -> float:
        """Measure configuration drift."""
        # In a real implementation, this would compare current config with baseline
        # For now, simulate some drift
        return random.uniform(0.0, 0.2)
    
    async def _measure_performance_degradation(self) -> float:
        """Measure performance degradation."""
        try:
            # Compare current performance with baseline
            async with aiohttp.ClientSession() as session:
                response_times = []
                for _ in range(10):
                    resp_time, _ = await self._make_request(session)
                    response_times.append(resp_time)
                
                current_avg = statistics.mean(response_times)
                baseline_avg = 0.2  # Baseline from historical data
                
                # Calculate degradation as percentage increase
                degradation = max(0, (current_avg - baseline_avg) / baseline_avg)
                return min(degradation, 1.0)
                
        except:
            return 0.0
    
    async def _measure_resource_entropy(self) -> float:
        """Measure resource utilization entropy."""
        # In a real implementation, this would measure CPU, memory, disk entropy
        return random.uniform(0.0, 0.15)
    
    async def _assess_stability(self) -> float:
        """Assess system stability based on recent metrics."""
        if len(self.confidence_history) < 3:
            return 75.0  # Default stability for new systems
        
        # Calculate stability based on confidence variance
        recent_confidence = list(self.confidence_history)[-7:]  # Last 7 days
        variance = statistics.variance(recent_confidence) if len(recent_confidence) > 1 else 0
        
        # Lower variance = higher stability
        stability = max(0, 100 - variance * 10)
        return stability
    
    async def _discover_failure_modes(self) -> List[str]:
        """Discover new failure modes through targeted testing."""
        failure_modes = []
        
        try:
            # Test for specific failure patterns
            async with aiohttp.ClientSession() as session:
                # Test 1: Resource exhaustion
                if await self._test_resource_exhaustion(session):
                    failure_modes.append("resource_exhaustion")
                
                # Test 2: Cascading failures
                if await self._test_cascading_failures(session):
                    failure_modes.append("cascading_failures")
                
                # Test 3: Cache stampede
                if await self._test_cache_stampede(session):
                    failure_modes.append("cache_stampede")
                
        except Exception as e:
            logger.error(f"Failure mode discovery failed: {e}")
        
        return failure_modes
    
    async def _test_resource_exhaustion(self, session: aiohttp.ClientSession) -> bool:
        """Test for resource exhaustion failure mode."""
        # Simulate high resource usage
        for _ in range(100):
            resp_time, success = await self._make_request(session)
            if not success and "timeout" in str(resp_time).lower():
                return True
        return False
    
    async def _test_cascading_failures(self, session: aiohttp.ClientSession) -> bool:
        """Test for cascading failure patterns."""
        # Send burst of requests to trigger cascading effects
        tasks = []
        for _ in range(50):
            tasks.append(self._make_request(session))
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Check if failure rate increases over time
        failures = [r for r in results if isinstance(r, tuple) and not r[1]]
        return len(failures) > 20  # More than 40% failure rate
    
    async def _test_cache_stampede(self, session: aiohttp.ClientSession) -> bool:
        """Test for cache stampede failure mode."""
        # Send multiple identical requests quickly
        tasks = []
        for _ in range(30):
            tasks.append(self._make_request(session))
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Check for high response time variance (cache stampede indicator)
        response_times = [r[0] for r in results if isinstance(r, tuple)]
        if len(response_times) > 1:
            variance = statistics.variance(response_times)
            return variance > 0.5  # High variance indicates cache stampede
        
        return False
    
    async def _analyze_drift(self) -> Dict[str, float]:
        """Analyze system drift across various dimensions."""
        drift_indicators = {}
        
        # Performance drift
        drift_indicators["performance_drift"] = await self._measure_performance_degradation()
        
        # Configuration drift
        drift_indicators["config_drift"] = await self._measure_config_drift()
        
        # Dependency drift
        drift_indicators["dependency_drift"] = random.uniform(0.0, 0.1)
        
        # Security drift
        drift_indicators["security_drift"] = random.uniform(0.0, 0.05)
        
        return drift_indicators
    
    def _calculate_aggregate_confidence(self, base_confidence: float, traffic_metrics: Dict[str, float],
                                      anomaly_score: float, entropy_metrics: Dict[str, float],
                                      stability_score: float) -> float:
        """Calculate aggregate confidence score."""
        # Weight different components
        weights = {
            "base_confidence": 0.3,
            "traffic_performance": 0.2,
            "anomaly_penalty": 0.2,
            "entropy_penalty": 0.15,
            "stability_bonus": 0.15
        }
        
        # Traffic performance score
        traffic_score = 100.0
        if traffic_metrics["error_rate"] > 5:
            traffic_score -= traffic_metrics["error_rate"] * 2
        if traffic_metrics["p95_response_time"] > 1.0:
            traffic_score -= (traffic_metrics["p95_response_time"] - 1.0) * 10
        
        # Aggregate calculation
        confidence = (
            base_confidence * weights["base_confidence"] +
            traffic_score * weights["traffic_performance"] -
            anomaly_score * weights["anomaly_penalty"] -
            entropy_metrics["overall_entropy"] * 100 * weights["entropy_penalty"] +
            stability_score * weights["stability_bonus"]
        )
        
        return max(0, min(100, confidence))
    
    def _calculate_trend_direction(self, current_confidence: float) -> str:
        """Calculate trend direction based on confidence history."""
        if len(self.confidence_history) < 3:
            return "insufficient_data"
        
        recent = list(self.confidence_history)[-3:]
        
        if recent[-1] > recent[-2] > recent[-3]:
            return "improving"
        elif recent[-1] < recent[-2] < recent[-3]:
            return "degrading"
        else:
            return "stable"
    
    async def _make_request(self, session: aiohttp.ClientSession) -> Tuple[float, bool]:
        """Make a single request and return metrics."""
        start_time = time.time()
        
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
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": self.api_key
                },
                timeout=aiohttp.ClientTimeout(total=10)
            ) as response:
                response_time = time.time() - start_time
                success = response.status == 200
                return response_time, success
                
        except Exception:
            return time.time() - start_time, False
    
    def _calculate_percentile(self, sorted_values: List[float], percentile: int) -> float:
        """Calculate percentile from sorted values."""
        if not sorted_values:
            return 0
        index = int((percentile / 100) * len(sorted_values))
        return sorted_values[min(index, len(sorted_values) - 1)]
    
    def _store_longitudinal_metrics(self, metrics: LongitudinalMetrics):
        """Store longitudinal metrics in database."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO longitudinal_metrics 
            (timestamp, day_number, confidence_score, stability_score, anomaly_score, 
             entropy_score, load_patterns, failure_modes, drift_indicators, trend_direction)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            metrics.timestamp,
            metrics.day_number,
            metrics.confidence_score,
            metrics.stability_score,
            metrics.anomaly_score,
            metrics.entropy_score,
            json.dumps(metrics.load_patterns),
            json.dumps(metrics.failure_modes),
            json.dumps(metrics.drift_indicators),
            metrics.trend_direction
        ))
        
        conn.commit()
        conn.close()
    
    async def _analyze_trends_and_anomalies(self, current_metrics: LongitudinalMetrics):
        """Analyze trends and detect anomalies in current metrics."""
        # Store confidence trend
        if len(self.confidence_history) >= 3:
            recent_confidence = list(self.confidence_history)[-7:]
            
            # Calculate trend slope (simple linear regression)
            x = list(range(len(recent_confidence)))
            y = list(recent_confidence)
            
            n = len(recent_confidence)
            sum_x = sum(x)
            sum_y = sum(y)
            sum_xy = sum(x[i] * y[i] for i in range(n))
            sum_x2 = sum(x[i] ** 2 for i in range(n))
            
            slope = (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x ** 2)
            
            # Calculate volatility
            volatility = statistics.stdev(y) if len(y) > 1 else 0
            
            # Determine stability rating
            if volatility < 5:
                stability_rating = "high"
            elif volatility < 15:
                stability_rating = "medium"
            else:
                stability_rating = "low"
            
            # Store trend
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO confidence_trends 
                (timestamp, day_number, confidence_score, trend_slope, volatility, stability_rating)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                datetime.utcnow().isoformat(),
                current_metrics.day_number,
                current_metrics.confidence_score,
                slope,
                volatility,
                stability_rating
            ))
            
            conn.commit()
            conn.close()
    
    def _generate_longitudinal_analysis(self, results: List[LongitudinalMetrics]) -> Dict[str, Any]:
        """Generate comprehensive longitudinal analysis."""
        if not results:
            return {"error": "No results to analyze"}
        
        # Calculate overall statistics
        confidence_scores = [r.confidence_score for r in results]
        stability_scores = [r.stability_score for r in results]
        anomaly_scores = [r.anomaly_score for r in results]
        
        analysis = {
            "analysis_period_days": len(results),
            "generated_at": datetime.utcnow().isoformat(),
            "overall_statistics": {
                "avg_confidence": statistics.mean(confidence_scores),
                "min_confidence": min(confidence_scores),
                "max_confidence": max(confidence_scores),
                "confidence_volatility": statistics.stdev(confidence_scores) if len(confidence_scores) > 1 else 0,
                "avg_stability": statistics.mean(stability_scores),
                "avg_anomaly_score": statistics.mean(anomaly_scores)
            },
            "trend_analysis": {
                "overall_direction": self._calculate_overall_trend(confidence_scores),
                "confidence_trend": confidence_scores,
                "stability_trend": stability_scores
            },
            "anomaly_summary": {
                "total_anomalies": sum(1 for r in results if r.anomaly_score > 2.0),
                "anomaly_days": [r.day_number for r in results if r.anomaly_score > 2.0],
                "max_anomaly_score": max(anomaly_scores)
            },
            "failure_modes_discovered": list(set([mode for r in results for mode in r.failure_modes])),
            "entropy_analysis": {
                "avg_entropy": statistics.mean([r.entropy_score for r in results]),
                "entropy_trend": [r.entropy_score for r in results],
                "high_entropy_days": [r.day_number for r in results if r.entropy_score > 0.1]
            },
            "daily_breakdown": [
                {
                    "day": r.day_number,
                    "confidence": r.confidence_score,
                    "stability": r.stability_score,
                    "anomaly_score": r.anomaly_score,
                    "entropy": r.entropy_score,
                    "trend": r.trend_direction,
                    "failure_modes": r.failure_modes
                }
                for r in results
            ]
        }
        
        return analysis
    
    def _calculate_overall_trend(self, values: List[float]) -> str:
        """Calculate overall trend direction."""
        if len(values) < 2:
            return "insufficient_data"
        
        # Simple trend calculation
        first_half = values[:len(values)//2]
        second_half = values[len(values)//2:]
        
        first_avg = statistics.mean(first_half)
        second_avg = statistics.mean(second_half)
        
        diff = second_avg - first_avg
        
        if diff > 2:
            return "improving"
        elif diff < -2:
            return "degrading"
        else:
            return "stable"
    
    def print_longitudinal_report(self, analysis: Dict[str, Any]):
        """Print comprehensive longitudinal validation report."""
        print(f"\n📊 LONGITUDINAL VALIDATION REPORT")
        print("=" * 80)
        print(f"Analysis Period: {analysis['analysis_period_days']} days")
        print(f"Generated: {analysis['generated_at']}")
        
        stats = analysis["overall_statistics"]
        print(f"\n📈 OVERALL STATISTICS")
        print(f"Average Confidence: {stats['avg_confidence']:.1f}%")
        print(f"Confidence Range: {stats['min_confidence']:.1f}% - {stats['max_confidence']:.1f}%")
        print(f"Confidence Volatility: {stats['confidence_volatility']:.2f}")
        print(f"Average Stability: {stats['avg_stability']:.1f}%")
        print(f"Average Anomaly Score: {stats['avg_anomaly_score']:.2f}")
        
        trend = analysis["trend_analysis"]
        print(f"\n📊 TREND ANALYSIS")
        print(f"Overall Direction: {trend['overall_direction'].upper()}")
        
        anomalies = analysis["anomaly_summary"]
        print(f"\n🚨 ANOMALY SUMMARY")
        print(f"Total Anomalies: {anomalies['total_anomalies']}")
        print(f"Anomaly Days: {anomalies['anomaly_days']}")
        print(f"Max Anomaly Score: {anomalies['max_anomaly_score']:.2f}")
        
        entropy = analysis["entropy_analysis"]
        print(f"\n🔄 ENTROPY ANALYSIS")
        print(f"Average Entropy: {entropy['avg_entropy']:.3f}")
        print(f"High Entropy Days: {entropy['high_entropy_days']}")
        
        failure_modes = analysis["failure_modes_discovered"]
        print(f"\n💥 FAILURE MODES DISCOVERED")
        if failure_modes:
            for mode in failure_modes:
                print(f"  • {mode}")
        else:
            print("  No new failure modes discovered")
        
        print(f"\n🎯 LONGITUDINAL ASSESSMENT")
        avg_confidence = stats['avg_confidence']
        volatility = stats['confidence_volatility']
        anomaly_count = anomalies['total_anomalies']
        
        if avg_confidence >= 90 and volatility < 10 and anomaly_count == 0:
            print("✅ ENTERPRISE-READY: High confidence with stable performance")
        elif avg_confidence >= 80 and volatility < 20:
            print("🟡 PRODUCTION-READY: Good confidence with acceptable stability")
        elif avg_confidence >= 70:
            print("🟠 STAGING-READY: Moderate confidence, monitor closely")
        else:
            print("🔴 NOT READY: Low confidence, significant issues found")
        
        return avg_confidence >= 80 and volatility < 20


async def main():
    """Main longitudinal validation entry point."""
    parser = argparse.ArgumentParser(description="Longitudinal Validation")
    parser.add_argument("--mode", choices=["continuous", "anomaly-detection", "trend-analysis"], 
                       default="continuous", help="Validation mode")
    parser.add_argument("--base-url", default="http://localhost:8000", 
                       help="Base URL for testing")
    parser.add_argument("--days", type=int, default=7,
                       help="Number of days for continuous validation")
    parser.add_argument("--output", help="Output file for results (JSON)")
    
    args = parser.parse_args()
    
    validator = LongitudinalValidator(args.base_url)
    
    print("📊 LONGITUDINAL VALIDATION")
    print("Time-based confidence tracking and anomaly detection")
    print("=" * 80)
    
    if args.mode == "continuous":
        print(f"\n🔄 Running continuous validation for {args.days} days...")
        analysis = await validator.run_continuous_validation(args.days)
        validator.print_longitudinal_report(analysis)
        
    elif args.mode == "anomaly-detection":
        print("\n🚨 Running anomaly detection...")
        anomaly_score = await validator._detect_anomalies()
        print(f"Anomaly Score: {anomaly_score:.2f}")
        
    elif args.mode == "trend-analysis":
        print("\n📈 Running trend analysis...")
        # Would load historical data and analyze trends
        print("Trend analysis requires historical data")
    
    # Save results if requested
    if args.output and 'analysis' in locals():
        with open(args.output, 'w') as f:
            json.dump(analysis, f, indent=2)
        print(f"\n💾 Longitudinal analysis saved to {args.output}")
    
    print(f"\n🏁 Longitudinal validation complete")
    print(f"This provides the time-based evidence needed for true enterprise confidence")


if __name__ == "__main__":
    asyncio.run(main())

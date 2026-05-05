#!/usr/bin/env python3
"""
Anomaly Detection System - Unknown Unknowns

The most critical enterprise validation component:
detects failures you didn't know to test for.

Unknown Unknowns:
- Weird latency spikes
- Unexpected retry patterns  
- Memory leaks under load
- Cache degradation patterns
- Dependency interaction failures
- Resource exhaustion cascades

Usage:
    python tests/enterprise/anomaly_detection.py --mode=continuous --duration=3600
    python tests/enterprise/anomaly_detection.py --mode=baseline
"""

import asyncio
import aiohttp
import time
import json
import sqlite3
import statistics
import argparse
from typing import Dict, List, Any, Tuple, Optional, Set
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
import logging
import numpy as np
from collections import defaultdict, deque, Counter
import psutil
import random

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class AnomalyEvent:
    """Anomaly event with severity and context."""
    timestamp: str
    anomaly_type: str
    severity: float  # 0.0 to 1.0
    description: str
    metrics_snapshot: Dict[str, Any]
    confidence: float
    resolved: bool = False


class AnomalyDetector:
    """Detects unknown unknowns in distributed system behavior."""
    
    def __init__(self, base_url: str = "http://localhost:8000", db_path: str = "anomalies.db"):
        self.base_url = base_url
        self.api_key = "test_api_key_for_local_testing_12345"
        self.db_path = db_path
        
        # Initialize anomaly database
        self._init_database()
        
        # Baseline metrics for comparison
        self.baselines = {}
        self.metric_history = defaultdict(lambda: deque(maxlen=100))
        
        # Anomaly detection thresholds
        self.z_score_threshold = 3.0  # 3 standard deviations
        self.trend_threshold = 0.5    # 50% change in trend
        self.pattern_threshold = 0.8   # 80% pattern deviation
        
        # Known anomaly patterns
        self.anomaly_patterns = {
            "latency_spike": self._detect_latency_spikes,
            "error_burst": self._detect_error_bursts,
            "retry_storm": self._detect_retry_storms,
            "memory_leak": self._detect_memory_leaks,
            "cache_degradation": self._detect_cache_degradation,
            "dependency_cascade": self._detect_dependency_cascades,
            "resource_exhaustion": self._detect_resource_exhaustion,
            "timing_drift": self._detect_timing_drift,
            "response_variance": self._detect_response_variance,
            "queue_anomaly": self._detect_queue_anomalies
        }
    
    def _init_database(self):
        """Initialize anomaly detection database."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS anomaly_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                anomaly_type TEXT,
                severity REAL,
                description TEXT,
                metrics_snapshot TEXT,
                confidence REAL,
                resolved BOOLEAN DEFAULT FALSE,
                resolution_time TEXT
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS metric_baselines (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                metric_name TEXT,
                baseline_mean REAL,
                baseline_std REAL,
                sample_size INTEGER
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS anomaly_patterns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                pattern_name TEXT,
                pattern_signature TEXT,
                frequency INTEGER,
                last_seen TEXT
            )
        ''')
        
        conn.commit()
        conn.close()
        logger.info("✅ Anomaly detection database initialized")
    
    async def establish_baselines(self, duration: int = 300) -> Dict[str, Dict[str, float]]:
        """Establish baseline metrics for anomaly detection."""
        logger.info(f"📊 Establishing baselines for {duration}s...")
        
        baselines = {}
        start_time = time.time()
        
        # Collect baseline metrics
        metrics_collectors = {
            "response_time": self._collect_response_time_metrics,
            "error_rate": self._collect_error_rate_metrics,
            "throughput": self._collect_throughput_metrics,
            "resource_usage": self._collect_resource_metrics,
            "queue_depth": self._collect_queue_metrics,
            "cache_performance": self._collect_cache_metrics
        }
        
        while time.time() - start_time < duration:
            for metric_name, collector in metrics_collectors.items():
                try:
                    metrics = await collector()
                    if metrics:
                        self.metric_history[metric_name].extend(metrics)
                except Exception as e:
                    logger.error(f"Failed to collect {metric_name}: {e}")
            
            await asyncio.sleep(5)  # Collect every 5 seconds
        
        # Calculate baselines
        for metric_name, history in self.metric_history.items():
            if len(history) >= 10:  # Need minimum samples
                values = list(history)
                baselines[metric_name] = {
                    "mean": statistics.mean(values),
                    "std": statistics.stdev(values) if len(values) > 1 else 0.0,
                    "min": min(values),
                    "max": max(values),
                    "count": len(values)
                }
                
                # Store in database
                self._store_baseline(metric_name, baselines[metric_name])
        
        self.baselines = baselines
        logger.info(f"✅ Baselines established for {len(baselines)} metrics")
        
        return baselines
    
    async def continuous_anomaly_detection(self, duration: int = 3600) -> List[AnomalyEvent]:
        """Run continuous anomaly detection for specified duration."""
        logger.info(f"🔍 Starting continuous anomaly detection for {duration}s...")
        
        if not self.baselines:
            logger.warning("⚠️ No baselines established, running baseline collection first")
            await self.establish_baselines(300)
        
        anomalies = []
        start_time = time.time()
        
        while time.time() - start_time < duration:
            # Run all anomaly detection patterns
            for pattern_name, detector in self.anomaly_patterns.items():
                try:
                    detected_anomalies = await detector()
                    anomalies.extend(detected_anomalies)
                    
                    # Store detected anomalies
                    for anomaly in detected_anomalies:
                        self._store_anomaly(anomaly)
                        
                except Exception as e:
                    logger.error(f"Anomaly detector {pattern_name} failed: {e}")
            
            await asyncio.sleep(30)  # Check every 30 seconds
        
        logger.info(f"🔍 Anomaly detection complete: {len(anomalies)} anomalies detected")
        return anomalies
    
    async def _detect_latency_spikes(self) -> List[AnomalyEvent]:
        """Detect unusual latency spikes."""
        anomalies = []
        
        if "response_time" not in self.baselines:
            return anomalies
        
        try:
            # Collect recent response times
            recent_times = []
            async with aiohttp.ClientSession() as session:
                for _ in range(20):
                    resp_time, _ = await self._make_request(session)
                    recent_times.append(resp_time)
            
            # Check for spikes
            baseline = self.baselines["response_time"]
            for i, resp_time in enumerate(recent_times):
                z_score = (resp_time - baseline["mean"]) / baseline["std"] if baseline["std"] > 0 else 0
                
                if z_score > self.z_score_threshold:
                    severity = min(z_score / 5.0, 1.0)
                    
                    anomaly = AnomalyEvent(
                        timestamp=datetime.utcnow().isoformat(),
                        anomaly_type="latency_spike",
                        severity=severity,
                        description=f"Response time spike: {resp_time:.3f}s (Z-score: {z_score:.2f})",
                        metrics_snapshot={
                            "response_time": resp_time,
                            "baseline_mean": baseline["mean"],
                            "z_score": z_score
                        },
                        confidence=min(z_score / 3.0, 1.0)
                    )
                    
                    anomalies.append(anomaly)
                    logger.warning(f"🚨 Latency spike detected: {resp_time:.3f}s (Z-score: {z_score:.2f})")
        
        except Exception as e:
            logger.error(f"Latency spike detection failed: {e}")
        
        return anomalies
    
    async def _detect_error_bursts(self) -> List[AnomalyEvent]:
        """Detect sudden bursts of errors."""
        anomalies = []
        
        try:
            # Collect recent error rates
            recent_errors = []
            async with aiohttp.ClientSession() as session:
                for _ in range(50):
                    _, success = await self._make_request(session)
                    recent_errors.append(0 if success else 1)
            
            # Check for error bursts using sliding window
            window_size = 10
            for i in range(len(recent_errors) - window_size + 1):
                window = recent_errors[i:i + window_size]
                error_rate = sum(window) / window_size
                
                if error_rate > 0.3:  # More than 30% errors
                    severity = min(error_rate, 1.0)
                    
                    anomaly = AnomalyEvent(
                        timestamp=datetime.utcnow().isoformat(),
                        anomaly_type="error_burst",
                        severity=severity,
                        description=f"Error burst detected: {error_rate*100:.1f}% error rate",
                        metrics_snapshot={
                            "error_rate": error_rate,
                            "window_size": window_size,
                            "failed_requests": sum(window)
                        },
                        confidence=error_rate
                    )
                    
                    anomalies.append(anomaly)
                    logger.warning(f"🚨 Error burst detected: {error_rate*100:.1f}% error rate")
        
        except Exception as e:
            logger.error(f"Error burst detection failed: {e}")
        
        return anomalies
    
    async def _detect_retry_storms(self) -> List[AnomalyEvent]:
        """Detect retry storms (many clients retrying simultaneously)."""
        anomalies = []
        
        try:
            # Simulate multiple clients with retry logic
            async def client_with_retries(client_id: int):
                retry_count = 0
                max_retries = 3
                
                async with aiohttp.ClientSession() as session:
                    for attempt in range(max_retries):
                        _, success = await self._make_request(session)
                        if success:
                            return client_id, retry_count
                        retry_count += 1
                        await asyncio.sleep(0.1 * (2 ** attempt))  # Exponential backoff
                
                return client_id, retry_count
            
            # Launch multiple clients
            tasks = [client_with_retries(i) for i in range(30)]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Analyze retry patterns
            retry_counts = [r[1] for r in results if isinstance(r, tuple)]
            high_retry_clients = sum(1 for count in retry_counts if count >= 2)
            
            if high_retry_clients > 10:  # More than 10 clients with high retries
                severity = min(high_retry_clients / 30, 1.0)
                
                anomaly = AnomalyEvent(
                    timestamp=datetime.utcnow().isoformat(),
                    anomaly_type="retry_storm",
                    severity=severity,
                    description=f"Retry storm: {high_retry_clients}/30 clients with high retry counts",
                    metrics_snapshot={
                        "high_retry_clients": high_retry_clients,
                        "total_clients": 30,
                        "avg_retry_count": statistics.mean(retry_counts) if retry_counts else 0
                    },
                    confidence=0.8
                )
                
                anomalies.append(anomaly)
                logger.warning(f"🚨 Retry storm detected: {high_retry_clients} clients with high retries")
        
        except Exception as e:
            logger.error(f"Retry storm detection failed: {e}")
        
        return anomalies
    
    async def _detect_memory_leaks(self) -> List[AnomalyEvent]:
        """Detect potential memory leaks."""
        anomalies = []
        
        try:
            # Monitor memory usage over time
            process = psutil.Process()
            memory_samples = []
            
            for _ in range(10):
                memory_info = process.memory_info()
                memory_mb = memory_info.rss / 1024 / 1024
                memory_samples.append(memory_mb)
                await asyncio.sleep(2)
            
            # Check for steady memory increase
            if len(memory_samples) >= 5:
                # Calculate trend
                x = list(range(len(memory_samples)))
                y = memory_samples
                
                n = len(memory_samples)
                sum_x = sum(x)
                sum_y = sum(y)
                sum_xy = sum(x[i] * y[i] for i in range(n))
                sum_x2 = sum(x[i] ** 2 for i in range(n))
                
                slope = (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x ** 2)
                
                # Positive slope indicates memory growth
                if slope > 5.0:  # Growing by more than 5MB per sample
                    severity = min(slope / 20.0, 1.0)
                    
                    anomaly = AnomalyEvent(
                        timestamp=datetime.utcnow().isoformat(),
                        anomaly_type="memory_leak",
                        severity=severity,
                        description=f"Memory leak detected: growing by {slope:.2f}MB per sample",
                        metrics_snapshot={
                            "memory_growth_rate": slope,
                            "current_memory": memory_samples[-1],
                            "memory_samples": memory_samples
                        },
                        confidence=0.7
                    )
                    
                    anomalies.append(anomaly)
                    logger.warning(f"🚨 Memory leak detected: {slope:.2f}MB/sample growth rate")
        
        except Exception as e:
            logger.error(f"Memory leak detection failed: {e}")
        
        return anomalies
    
    async def _detect_cache_degradation(self) -> List[AnomalyEvent]:
        """Detect cache performance degradation."""
        anomalies = []
        
        try:
            # Test cache performance with identical requests
            cache_times = []
            
            async with aiohttp.ClientSession() as session:
                # First request (cache miss)
                start_time = time.time()
                await self._make_request(session)
                first_time = time.time() - start_time
                
                # Subsequent requests (should be cache hits)
                for _ in range(10):
                    start_time = time.time()
                    await self._make_request(session)
                    cache_times.append(time.time() - start_time)
            
            # Cache hit should be significantly faster
            avg_cache_time = statistics.mean(cache_times)
            cache_speedup = first_time / avg_cache_time if avg_cache_time > 0 else 1.0
            
            # If cache speedup is low, cache might be degraded
            if cache_speedup < 2.0:  # Less than 2x speedup
                severity = 1.0 - (cache_speedup - 1.0)
                
                anomaly = AnomalyEvent(
                    timestamp=datetime.utcnow().isoformat(),
                    anomaly_type="cache_degradation",
                    severity=severity,
                    description=f"Cache degradation: only {cache_speedup:.2f}x speedup",
                    metrics_snapshot={
                        "cache_speedup": cache_speedup,
                        "first_request_time": first_time,
                        "avg_cache_time": avg_cache_time
                    },
                    confidence=0.6
                )
                
                anomalies.append(anomaly)
                logger.warning(f"🚨 Cache degradation detected: {cache_speedup:.2f}x speedup only")
        
        except Exception as e:
            logger.error(f"Cache degradation detection failed: {e}")
        
        return anomalies
    
    async def _detect_dependency_cascades(self) -> List[AnomalyEvent]:
        """Detect cascading failures across dependencies."""
        anomalies = []
        
        try:
            # Test multiple endpoints simultaneously
            endpoints = [
                "/api/v1/campaigns/generate",
                "/health",
                "/metrics"
            ]
            
            async def test_endpoint(endpoint: str):
                try:
                    async with aiohttp.ClientSession() as session:
                        start_time = time.time()
                        async with session.get(f"{self.base_url}{endpoint}", timeout=5) as response:
                            response_time = time.time() - start_time
                            return endpoint, response.status, response_time
                except Exception:
                    return endpoint, 500, 5.0
            
            # Test all endpoints
            tasks = [test_endpoint(ep) for ep in endpoints]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Check for cascade patterns
            failed_endpoints = [r for r in results if isinstance(r, tuple) and r[1] >= 500]
            slow_endpoints = [r for r in results if isinstance(r, tuple) and r[2] > 2.0]
            
            if len(failed_endpoints) > 1:  # Multiple endpoints failing
                severity = len(failed_endpoints) / len(endpoints)
                
                anomaly = AnomalyEvent(
                    timestamp=datetime.utcnow().isoformat(),
                    anomaly_type="dependency_cascade",
                    severity=severity,
                    description=f"Dependency cascade: {len(failed_endpoints)} endpoints failing",
                    metrics_snapshot={
                        "failed_endpoints": [r[0] for r in failed_endpoints],
                        "slow_endpoints": [r[0] for r in slow_endpoints],
                        "total_endpoints": len(endpoints)
                    },
                    confidence=0.8
                )
                
                anomalies.append(anomaly)
                logger.warning(f"🚨 Dependency cascade detected: {len(failed_endpoints)} endpoints failing")
        
        except Exception as e:
            logger.error(f"Dependency cascade detection failed: {e}")
        
        return anomalies
    
    async def _detect_resource_exhaustion(self) -> List[AnomalyEvent]:
        """Detect resource exhaustion patterns."""
        anomalies = []
        
        try:
            # Monitor system resources
            cpu_percent = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage('/')
            
            # Check for high resource usage
            if cpu_percent > 90:
                anomaly = AnomalyEvent(
                    timestamp=datetime.utcnow().isoformat(),
                    anomaly_type="resource_exhaustion",
                    severity=cpu_percent / 100.0,
                    description=f"High CPU usage: {cpu_percent:.1f}%",
                    metrics_snapshot={
                        "cpu_percent": cpu_percent,
                        "memory_percent": memory.percent,
                        "disk_percent": disk.percent
                    },
                    confidence=0.9
                )
                anomalies.append(anomaly)
                logger.warning(f"🚨 High CPU usage: {cpu_percent:.1f}%")
            
            if memory.percent > 90:
                anomaly = AnomalyEvent(
                    timestamp=datetime.utcnow().isoformat(),
                    anomaly_type="resource_exhaustion",
                    severity=memory.percent / 100.0,
                    description=f"High memory usage: {memory.percent:.1f}%",
                    metrics_snapshot={
                        "cpu_percent": cpu_percent,
                        "memory_percent": memory.percent,
                        "disk_percent": disk.percent
                    },
                    confidence=0.9
                )
                anomalies.append(anomaly)
                logger.warning(f"🚨 High memory usage: {memory.percent:.1f}%")
        
        except Exception as e:
            logger.error(f"Resource exhaustion detection failed: {e}")
        
        return anomalies
    
    async def _detect_timing_drift(self) -> List[AnomalyEvent]:
        """Detect timing drift in system responses."""
        anomalies = []
        
        try:
            # Measure response timing patterns
            timing_samples = []
            
            async with aiohttp.ClientSession() as session:
                for _ in range(30):
                    start_time = time.time()
                    await self._make_request(session)
                    timing_samples.append(time.time() - start_time)
                    await asyncio.sleep(0.5)
            
            # Check for timing drift using variance
            if len(timing_samples) > 5:
                variance = statistics.variance(timing_samples)
                mean_time = statistics.mean(timing_samples)
                
                # High variance indicates timing drift
                coefficient_of_variation = (variance ** 0.5) / mean_time
                
                if coefficient_of_variation > 0.5:  # CV > 50%
                    severity = min(coefficient_of_variation, 1.0)
                    
                    anomaly = AnomalyEvent(
                        timestamp=datetime.utcnow().isoformat(),
                        anomaly_type="timing_drift",
                        severity=severity,
                        description=f"Timing drift detected: CV = {coefficient_of_variation:.3f}",
                        metrics_snapshot={
                            "coefficient_of_variation": coefficient_of_variation,
                            "mean_response_time": mean_time,
                            "variance": variance,
                            "sample_count": len(timing_samples)
                        },
                        confidence=0.7
                    )
                    
                    anomalies.append(anomaly)
                    logger.warning(f"🚨 Timing drift detected: CV = {coefficient_of_variation:.3f}")
        
        except Exception as e:
            logger.error(f"Timing drift detection failed: {e}")
        
        return anomalies
    
    async def _detect_response_variance(self) -> List[AnomalyEvent]:
        """Detect unusual response time variance."""
        anomalies = []
        
        try:
            # Collect response times with different payloads
            payloads = [
                {"city": "mumbai", "business_type": "jewelry", "budget": 25000},
                {"city": "delhi", "business_type": "restaurant", "budget": 15000},
                {"city": "bangalore", "business_type": "electronics", "budget": 50000}
            ]
            
            response_times_by_payload = defaultdict(list)
            
            async with aiohttp.ClientSession() as session:
                for payload in payloads:
                    for _ in range(10):
                        start_time = time.time()
                        await self._make_request_with_payload(session, payload)
                        response_time = time.time() - start_time
                        response_times_by_payload[str(payload)].append(response_time)
            
            # Check for unusual variance between payloads
            variances = {}
            for payload, times in response_times_by_payload.items():
                if len(times) > 1:
                    variances[payload] = statistics.variance(times)
            
            if len(variances) > 1:
                max_variance = max(variances.values())
                min_variance = min(variances.values())
                
                if max_variance > min_variance * 5:  # One payload has 5x more variance
                    severity = min(max_variance / (min_variance * 10), 1.0)
                    
                    anomaly = AnomalyEvent(
                        timestamp=datetime.utcnow().isoformat(),
                        anomaly_type="response_variance",
                        severity=severity,
                        description=f"Unusual response variance: max={max_variance:.6f}, min={min_variance:.6f}",
                        metrics_snapshot={
                            "variances": variances,
                            "variance_ratio": max_variance / min_variance if min_variance > 0 else float('inf')
                        },
                        confidence=0.6
                    )
                    
                    anomalies.append(anomaly)
                    logger.warning(f"🚨 Unusual response variance detected")
        
        except Exception as e:
            logger.error(f"Response variance detection failed: {e}")
        
        return anomalies
    
    async def _detect_queue_anomalies(self) -> List[AnomalyEvent]:
        """Detect queue-related anomalies."""
        anomalies = []
        
        try:
            # Monitor queue depth over time
            queue_depths = []
            
            for _ in range(10):
                depth = await self._get_queue_depth()
                queue_depths.append(depth)
                await asyncio.sleep(3)
            
            # Check for queue anomalies
            if len(queue_depths) > 3:
                max_depth = max(queue_depths)
                avg_depth = statistics.mean(queue_depths)
                
                # Queue depth spike
                if max_depth > avg_depth * 3:
                    severity = min(max_depth / 1000, 1.0)
                    
                    anomaly = AnomalyEvent(
                        timestamp=datetime.utcnow().isoformat(),
                        anomaly_type="queue_anomaly",
                        severity=severity,
                        description=f"Queue depth spike: max={max_depth}, avg={avg_depth:.1f}",
                        metrics_snapshot={
                            "max_depth": max_depth,
                            "avg_depth": avg_depth,
                            "depth_samples": queue_depths
                        },
                        confidence=0.7
                    )
                    
                    anomalies.append(anomaly)
                    logger.warning(f"🚨 Queue depth spike detected: max={max_depth}")
        
        except Exception as e:
            logger.error(f"Queue anomaly detection failed: {e}")
        
        return anomalies
    
    # Metric collection methods
    async def _collect_response_time_metrics(self) -> List[float]:
        """Collect response time metrics."""
        times = []
        async with aiohttp.ClientSession() as session:
            for _ in range(5):
                resp_time, _ = await self._make_request(session)
                times.append(resp_time)
        return times
    
    async def _collect_error_rate_metrics(self) -> List[float]:
        """Collect error rate metrics."""
        errors = []
        async with aiohttp.ClientSession() as session:
            for _ in range(10):
                _, success = await self._make_request(session)
                errors.append(0 if success else 1)
        return errors
    
    async def _collect_throughput_metrics(self) -> List[float]:
        """Collect throughput metrics."""
        start_time = time.time()
        successful_requests = 0
        
        async with aiohttp.ClientSession() as session:
            for _ in range(20):
                _, success = await self._make_request(session)
                if success:
                    successful_requests += 1
        
        duration = time.time() - start_time
        throughput = successful_requests / duration if duration > 0 else 0
        return [throughput]
    
    async def _collect_resource_metrics(self) -> List[float]:
        """Collect resource usage metrics."""
        cpu_percent = psutil.cpu_percent()
        memory = psutil.virtual_memory()
        return [cpu_percent, memory.percent]
    
    async def _collect_queue_metrics(self) -> List[float]:
        """Collect queue depth metrics."""
        depth = await self._get_queue_depth()
        return [depth]
    
    async def _collect_cache_metrics(self) -> List[float]:
        """Collect cache performance metrics."""
        # This would require cache-specific metrics
        return [random.uniform(0.7, 0.9)]  # Placeholder cache hit rate
    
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
    
    async def _make_request_with_payload(self, session: aiohttp.ClientSession, payload: Dict[str, Any]) -> bool:
        """Make a request with specific payload."""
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
                return response.status == 200
        except Exception:
            return False
    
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
    
    def _store_baseline(self, metric_name: str, baseline: Dict[str, float]):
        """Store baseline metrics in database."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO metric_baselines 
            (timestamp, metric_name, baseline_mean, baseline_std, sample_size)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            datetime.utcnow().isoformat(),
            metric_name,
            baseline["mean"],
            baseline["std"],
            baseline["count"]
        ))
        
        conn.commit()
        conn.close()
    
    def _store_anomaly(self, anomaly: AnomalyEvent):
        """Store anomaly event in database."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO anomaly_events 
            (timestamp, anomaly_type, severity, description, metrics_snapshot, confidence)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            anomaly.timestamp,
            anomaly.anomaly_type,
            anomaly.severity,
            anomaly.description,
            json.dumps(anomaly.metrics_snapshot),
            anomaly.confidence
        ))
        
        conn.commit()
        conn.close()
    
    def generate_anomaly_report(self, hours: int = 24) -> Dict[str, Any]:
        """Generate comprehensive anomaly report."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Get recent anomalies
        since_time = (datetime.utcnow() - timedelta(hours=hours)).isoformat()
        
        cursor.execute('''
            SELECT anomaly_type, COUNT(*), AVG(severity), MAX(severity)
            FROM anomaly_events 
            WHERE timestamp > ?
            GROUP BY anomaly_type
            ORDER BY COUNT(*) DESC
        ''', (since_time,))
        
        anomaly_summary = cursor.fetchall()
        
        cursor.execute('''
            SELECT COUNT(*), AVG(severity)
            FROM anomaly_events 
            WHERE timestamp > ?
        ''', (since_time,))
        
        total_anomalies = cursor.fetchone()
        
        cursor.execute('''
            SELECT timestamp, anomaly_type, severity, description
            FROM anomaly_events 
            WHERE timestamp > ?
            ORDER BY severity DESC
            LIMIT 10
        ''', (since_time,))
        
        top_anomalies = cursor.fetchall()
        
        conn.close()
        
        return {
            "report_period_hours": hours,
            "generated_at": datetime.utcnow().isoformat(),
            "total_anomalies": total_anomalies[0] if total_anomalies else (0, 0),
            "anomaly_summary": [
                {
                    "type": row[0],
                    "count": row[1],
                    "avg_severity": row[2],
                    "max_severity": row[3]
                }
                for row in anomaly_summary
            ],
            "top_anomalies": [
                {
                    "timestamp": row[0],
                    "type": row[1],
                    "severity": row[2],
                    "description": row[3]
                }
                for row in top_anomalies
            ]
        }
    
    def print_anomaly_report(self, report: Dict[str, Any]):
        """Print anomaly detection report."""
        print(f"\n🔍 ANOMALY DETECTION REPORT")
        print("=" * 80)
        print(f"Report Period: Last {report['report_period_hours']} hours")
        print(f"Generated: {report['generated_at']}")
        
        total_count, avg_severity = report["total_anomalies"]
        print(f"\n📊 SUMMARY")
        print(f"Total Anomalies: {total_count}")
        print(f"Average Severity: {avg_severity:.3f}")
        
        if report["anomaly_summary"]:
            print(f"\n🚨 ANOMALY BREAKDOWN")
            for anomaly in report["anomaly_summary"]:
                severity_level = "🔴 CRITICAL" if anomaly["avg_severity"] > 0.8 else "🟡 HIGH" if anomaly["avg_severity"] > 0.5 else "🟢 MEDIUM"
                print(f"  {severity_level} {anomaly['type']}: {anomaly['count']} occurrences (avg severity: {anomaly['avg_severity']:.3f})")
        
        if report["top_anomalies"]:
            print(f"\n🔥 TOP ANOMALIES")
            for i, anomaly in enumerate(report["top_anomalies"][:5], 1):
                print(f"  {i}. [{anomaly['timestamp']}] {anomaly['type']} (severity: {anomaly['severity']:.3f})")
                print(f"     {anomaly['description']}")
        
        print(f"\n🎯 ANOMALY ASSESSMENT")
        if total_count == 0:
            print("✅ NO ANOMALIES: System behaving normally")
        elif total_count <= 5 and avg_severity < 0.5:
            print("🟡 MINOR ANOMALIES: System stable with minor issues")
        elif total_count <= 15 and avg_severity < 0.7:
            print("🟠 MODERATE ANOMALIES: System needs attention")
        else:
            print("🔴 CRITICAL ANOMALIES: System requires immediate investigation")


async def main():
    """Main anomaly detection entry point."""
    parser = argparse.ArgumentParser(description="Anomaly Detection System")
    parser.add_argument("--mode", choices=["baseline", "continuous", "report"], 
                       default="continuous", help="Detection mode")
    parser.add_argument("--base-url", default="http://localhost:8000", 
                       help="Base URL for testing")
    parser.add_argument("--duration", type=int, default=3600,
                       help="Duration in seconds for continuous mode")
    parser.add_argument("--baseline-duration", type=int, default=300,
                       help="Baseline collection duration")
    parser.add_argument("--report-hours", type=int, default=24,
                       help="Report period in hours")
    parser.add_argument("--output", help="Output file for results (JSON)")
    
    args = parser.parse_args()
    
    detector = AnomalyDetector(args.base_url)
    
    print("🔍 ANOMALY DETECTION SYSTEM")
    print("Detecting unknown unknowns in distributed system behavior")
    print("=" * 80)
    
    if args.mode == "baseline":
        print(f"\n📊 Establishing baselines for {args.baseline_duration}s...")
        baselines = await detector.establish_baselines(args.baseline_duration)
        print(f"✅ Baselines established for {len(baselines)} metrics")
        
    elif args.mode == "continuous":
        print(f"\n🔍 Starting continuous anomaly detection for {args.duration}s...")
        anomalies = await detector.continuous_anomaly_detection(args.duration)
        print(f"🔍 Detection complete: {len(anomalies)} anomalies detected")
        
        # Print summary
        severity_counts = defaultdict(int)
        for anomaly in anomalies:
            if anomaly.severity > 0.8:
                severity_counts["critical"] += 1
            elif anomaly.severity > 0.5:
                severity_counts["high"] += 1
            else:
                severity_counts["medium"] += 1
        
        print(f"📊 Severity Breakdown:")
        for severity, count in severity_counts.items():
            print(f"  {severity.upper()}: {count}")
    
    elif args.mode == "report":
        print(f"\n📋 Generating anomaly report for last {args.report_hours} hours...")
        report = detector.generate_anomaly_report(args.report_hours)
        detector.print_anomaly_report(report)
        
        # Save report if requested
        if args.output:
            with open(args.output, 'w') as f:
                json.dump(report, f, indent=2)
            print(f"\n💾 Anomaly report saved to {args.output}")
    
    print(f"\n🏁 Anomaly detection complete")
    print(f"This system detects the unknown unknowns that traditional testing misses")


if __name__ == "__main__":
    asyncio.run(main())

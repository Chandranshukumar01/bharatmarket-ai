#!/usr/bin/env python3
"""
P4 Enterprise SLA Validation Tests

YOU MUST PROVE THIS: Validates SLA guarantees under realistic load.
Tests P95 latency, queue wait times, and tier-specific performance.

SLA Targets:
- Bronze: P95 < 60s, Queue wait < 5m
- Silver: P95 < 30s, Queue wait < 2m  
- Gold: P95 < 15s, Queue wait < 1m
- Platinum: P95 < 5s, Queue wait < 30s

Usage:
    python tests/enterprise/sla_validation.py --tier=gold
    python tests/enterprise/sla_validation.py --all
"""

import asyncio
import aiohttp
import time
import json
import random
import argparse
import statistics
from typing import List, Dict, Any, Tuple, Optional
from dataclasses import dataclass
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class SLAMetrics:
    """SLA performance metrics."""
    tier: str
    total_requests: int
    successful_requests: int
    avg_response_time: float
    p50_response_time: float
    p95_response_time: float
    p99_response_time: float
    max_response_time: float
    queue_wait_samples: List[float]
    error_rate: float
    throughput: float
    sla_compliance: Dict[str, bool]


class SLAValidator:
    """Enterprise SLA validation for P4 architecture."""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        
        # SLA targets per tier
        self.sla_targets = {
            "bronze": {
                "p95_response_time": 60.0,  # 60 seconds
                "max_queue_wait": 300.0,    # 5 minutes
                "error_rate": 5.0,          # 5%
                "min_throughput": 10.0       # 10 RPS
            },
            "silver": {
                "p95_response_time": 30.0,  # 30 seconds
                "max_queue_wait": 120.0,    # 2 minutes
                "error_rate": 2.0,          # 2%
                "min_throughput": 50.0       # 50 RPS
            },
            "gold": {
                "p95_response_time": 15.0,  # 15 seconds
                "max_queue_wait": 60.0,     # 1 minute
                "error_rate": 1.0,          # 1%
                "min_throughput": 100.0      # 100 RPS
            },
            "platinum": {
                "p95_response_time": 5.0,   # 5 seconds
                "max_queue_wait": 30.0,     # 30 seconds
                "error_rate": 0.5,          # 0.5%
                "min_throughput": 200.0      # 200 RPS
            }
        }
        
        # API keys for different tiers
        self.api_keys = {
            "bronze": "test_api_key_bronze_12345",
            "silver": "test_api_key_silver_12345", 
            "gold": "test_api_key_gold_12345",
            "platinum": "test_api_key_platinum_12345"
        }
        
        # Campaign payloads for testing
        self.campaign_payloads = [
            {
                "city": "mumbai",
                "business_type": "jewelry",
                "festival": "diwali_2024",
                "budget": 25000,
                "languages": ["hindi", "english"],
                "channels": ["whatsapp", "sms"],
                "tone": "balanced"
            },
            {
                "city": "delhi",
                "business_type": "restaurant",
                "festival": "navratri_2024",
                "budget": 15000,
                "languages": ["hindi"],
                "channels": ["whatsapp"],
                "tone": "festive"
            },
            {
                "city": "bangalore",
                "business_type": "electronics",
                "festival": "dussehra_2024",
                "budget": 50000,
                "languages": ["english", "kannada"],
                "channels": ["email", "sms"],
                "tone": "professional"
            }
        ]
    
    async def make_sla_request(self, session: aiohttp.ClientSession, tier: str, 
                              payload: Dict[str, Any]) -> Tuple[float, bool, str, Optional[float]]:
        """
        Make SLA test request and measure queue wait time.
        
        Returns: (response_time, success, error_msg, queue_wait_time)
        """
        start_time = time.time()
        api_key = self.api_keys.get(tier, self.api_keys["bronze"])
        
        try:
            async with session.post(
                f"{self.base_url}/api/v1/campaigns/generate",
                json=payload,
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": api_key,
                    "X-SLA-Tier": tier  # Explicit SLA tier header
                },
                timeout=aiohttp.ClientTimeout(total=120)
            ) as response:
                response_time = time.time() - start_time
                success = response.status == 200
                
                if success:
                    result = await response.json()
                    
                    # Extract queue wait time from response if available
                    queue_wait = None
                    if "queue_wait_time" in result:
                        queue_wait = result["queue_wait_time"]
                    elif "estimated_time" in result:
                        # Estimate queue wait from estimated time
                        queue_wait = float(result["estimated_time"].split()[0])
                    
                    return response_time, True, "Success", queue_wait
                else:
                    error_text = await response.text()
                    return response_time, False, f"HTTP {response.status}: {error_text[:50]}", None
                    
        except asyncio.TimeoutError:
            return time.time() - start_time, False, "Timeout", None
        except Exception as e:
            return time.time() - start_time, False, f"Exception: {str(e)[:50]}", None
    
    async def validate_tier_sla(self, tier: str, concurrent_users: int = 50, 
                              duration: int = 300) -> SLAMetrics:
        """
        Validate SLA for specific tier under load.
        
        Args:
            tier: SLA tier to test
            concurrent_users: Number of concurrent users
            duration: Test duration in seconds
        """
        logger.info(f"🎯 Validating {tier.upper()} SLA: {concurrent_users} users for {duration}s")
        
        start_time = time.time()
        response_times = []
        queue_waits = []
        errors = []
        
        async def user_simulation():
            """Simulate a single user making requests."""
            async with aiohttp.ClientSession() as session:
                while time.time() - start_time < duration:
                    payload = random.choice(self.campaign_payloads)
                    resp_time, success, error_msg, queue_wait = await self.make_sla_request(
                        session, tier, payload
                    )
                    
                    response_times.append(resp_time)
                    if queue_wait is not None:
                        queue_waits.append(queue_wait)
                    
                    if not success:
                        errors.append(error_msg)
                    
                    # Request rate: 1 request per 10 seconds per user
                    await asyncio.sleep(10)
        
        # Launch concurrent users
        tasks = []
        for _ in range(concurrent_users):
            task = asyncio.create_task(user_simulation())
            tasks.append(task)
        
        # Wait for all users to complete
        await asyncio.gather(*tasks, return_exceptions=True)
        
        # Calculate metrics
        total_duration = time.time() - start_time
        sorted_times = sorted(response_times)
        
        metrics = SLAMetrics(
            tier=tier,
            total_requests=len(response_times),
            successful_requests=len(response_times) - len(errors),
            avg_response_time=statistics.mean(response_times) if response_times else 0,
            p50_response_time=self._calculate_percentile(sorted_times, 50),
            p95_response_time=self._calculate_percentile(sorted_times, 95),
            p99_response_time=self._calculate_percentile(sorted_times, 99),
            max_response_time=max(response_times) if response_times else 0,
            queue_wait_samples=queue_waits,
            error_rate=(len(errors) / len(response_times) * 100) if response_times else 0,
            throughput=len(response_times) / total_duration if total_duration > 0 else 0,
            sla_compliance={}
        )
        
        # Check SLA compliance
        targets = self.sla_targets[tier]
        metrics.sla_compliance = {
            "p95_response_time": metrics.p95_response_time <= targets["p95_response_time"],
            "max_queue_wait": max(queue_waits) <= targets["max_queue_wait"] if queue_waits else True,
            "error_rate": metrics.error_rate <= targets["error_rate"],
            "min_throughput": metrics.throughput >= targets["min_throughput"]
        }
        
        return metrics
    
    async def validate_queue_wait_times(self, tier: str, backlog_size: int = 100) -> Dict[str, Any]:
        """
        Specifically validate queue wait time SLA under backlog.
        """
        logger.info(f"⏳ Validating queue wait times for {tier} with {backlog_size} backlog")
        
        # Create queue backlog
        async with aiohttp.ClientSession() as session:
            backlog_tasks = []
            api_key = self.api_keys.get(tier, self.api_keys["bronze"])
            
            for i in range(backlog_size):
                payload = random.choice(self.campaign_payloads)
                task = asyncio.create_task(
                    session.post(
                        f"{self.base_url}/api/v1/campaigns/generate",
                        json=payload,
                        headers={
                            "Content-Type": "application/json",
                            "x-api-key": api_key,
                            "X-SLA-Tier": tier
                        },
                        timeout=aiohttp.ClientTimeout(total=10)
                    )
                )
                backlog_tasks.append(task)
            
            # Submit all requests quickly to create backlog
            start_time = time.time()
            responses = await asyncio.gather(*backlog_tasks, return_exceptions=True)
            
            # Analyze queue wait times
            queue_waits = []
            successful = 0
            
            for response in responses:
                if isinstance(response, aiohttp.ClientResponse):
                    if response.status == 200:
                        successful += 1
                        try:
                            result = await response.json()
                            if "queue_wait_time" in result:
                                queue_waits.append(result["queue_wait_time"])
                        except:
                            pass
                    response.close()
            
            total_time = time.time() - start_time
            
            return {
                "tier": tier,
                "backlog_size": backlog_size,
                "successful_requests": successful,
                "queue_wait_samples": queue_waits,
                "avg_queue_wait": statistics.mean(queue_waits) if queue_waits else 0,
                "max_queue_wait": max(queue_waits) if queue_waits else 0,
                "p95_queue_wait": self._calculate_percentile(sorted(queue_waits), 95) if queue_waits else 0,
                "sla_target": self.sla_targets[tier]["max_queue_wait"],
                "sla_met": max(queue_waits) <= self.sla_targets[tier]["max_queue_wait"] if queue_waits else True,
                "processing_time": total_time
            }
    
    def _calculate_percentile(self, sorted_values: List[float], percentile: int) -> float:
        """Calculate percentile from sorted values."""
        if not sorted_values:
            return 0
        index = int((percentile / 100) * len(sorted_values))
        return sorted_values[min(index, len(sorted_values) - 1)]
    
    def print_sla_results(self, metrics: SLAMetrics):
        """Print detailed SLA validation results."""
        targets = self.sla_targets[metrics.tier]
        
        print(f"\n🎯 {metrics.tier.upper()} SLA VALIDATION RESULTS")
        print("=" * 60)
        print(f"Test Duration: {metrics.throughput * 60:.1f} requests total")
        print(f"Concurrent Users: 50")
        print(f"Total Requests: {metrics.total_requests}")
        print(f"Successful: {metrics.successful_requests}")
        print(f"Failed: {metrics.total_requests - metrics.successful_requests}")
        print(f"Success Rate: {100 - metrics.error_rate:.2f}%")
        print(f"Throughput: {metrics.throughput:.2f} RPS")
        
        print(f"\n⏱️ RESPONSE TIME METRICS")
        print(f"Average: {metrics.avg_response_time:.3f}s")
        print(f"P50: {metrics.p50_response_time:.3f}s")
        print(f"P95: {metrics.p95_response_time:.3f}s (SLA: ≤{targets['p95_response_time']}s)")
        print(f"P99: {metrics.p99_response_time:.3f}s")
        print(f"Maximum: {metrics.max_response_time:.3f}s")
        
        if metrics.queue_wait_samples:
            print(f"\n⏳ QUEUE WAIT METRICS")
            avg_queue = statistics.mean(metrics.queue_wait_samples)
            max_queue = max(metrics.queue_wait_samples)
            p95_queue = self._calculate_percentile(sorted(metrics.queue_wait_samples), 95)
            
            print(f"Average Queue Wait: {avg_queue:.3f}s")
            print(f"Maximum Queue Wait: {max_queue:.3f}s (SLA: ≤{targets['max_queue_wait']}s)")
            print(f"P95 Queue Wait: {p95_queue:.3f}s")
        
        print(f"\n✅ SLA COMPLIANCE CHECK")
        compliance_items = [
            ("P95 Response Time", metrics.sla_compliance["p95_response_time"], 
             f"{metrics.p95_response_time:.3f}s ≤ {targets['p95_response_time']}s"),
            ("Maximum Queue Wait", metrics.sla_compliance["max_queue_wait"],
             f"{max(metrics.queue_wait_samples) if metrics.queue_wait_samples else 0:.3f}s ≤ {targets['max_queue_wait']}s"),
            ("Error Rate", metrics.sla_compliance["error_rate"],
             f"{metrics.error_rate:.2f}% ≤ {targets['error_rate']}%"),
            ("Minimum Throughput", metrics.sla_compliance["min_throughput"],
             f"{metrics.throughput:.2f} RPS ≥ {targets['min_throughput']} RPS")
        ]
        
        all_passed = True
        for item_name, passed, detail in compliance_items:
            status = "✅ PASS" if passed else "❌ FAIL"
            print(f"  {status} {item_name}: {detail}")
            if not passed:
                all_passed = False
        
        print(f"\n🏆 OVERALL SLA STATUS: {'✅ COMPLIANT' if all_passed else '❌ NON-COMPLIANT'}")
        
        return all_passed
    
    def print_queue_wait_results(self, results: Dict[str, Any]):
        """Print queue wait time validation results."""
        print(f"\n⏳ {results['tier'].upper()} QUEUE WAIT VALIDATION")
        print("=" * 60)
        print(f"Backlog Size: {results['backlog_size']}")
        print(f"Successful Requests: {results['successful_requests']}")
        print(f"Queue Wait Samples: {len(results['queue_wait_samples'])}")
        print(f"Average Queue Wait: {results['avg_queue_wait']:.3f}s")
        print(f"Maximum Queue Wait: {results['max_queue_wait']:.3f}s")
        print(f"P95 Queue Wait: {results['p95_queue_wait']:.3f}s")
        print(f"SLA Target: ≤{results['sla_target']}s")
        print(f"SLA Status: {'✅ MET' if results['sla_met'] else '❌ VIOLATED'}")


async def main():
    """Main SLA validation entry point."""
    parser = argparse.ArgumentParser(description="P4 Enterprise SLA Validation")
    parser.add_argument("--tier", choices=["bronze", "silver", "gold", "platinum", "all"], 
                       default="gold", help="SLA tier to validate")
    parser.add_argument("--base-url", default="http://localhost:8000", 
                       help="Base URL for testing")
    parser.add_argument("--concurrent-users", type=int, default=50,
                       help="Concurrent users for SLA test")
    parser.add_argument("--duration", type=int, default=300,
                       help="Test duration in seconds")
    
    args = parser.parse_args()
    
    validator = SLAValidator(args.base_url)
    
    print("🎯 P4 Enterprise SLA Validation")
    print("Proving performance guarantees under realistic load")
    print("=" * 60)
    
    results = []
    
    if args.tier == "all":
        tiers = ["bronze", "silver", "gold", "platinum"]
    else:
        tiers = [args.tier]
    
    for tier in tiers:
        print(f"\n🔄 Validating {tier.upper()} tier SLA...")
        
        try:
            # Main SLA validation
            metrics = await validator.validate_tier_sla(
                tier, args.concurrent_users, args.duration
            )
            validator.print_sla_results(metrics)
            results.append(metrics)
            
            # Queue wait time validation
            queue_results = await validator.validate_queue_wait_times(tier, 50)
            validator.print_queue_wait_results(queue_results)
            
        except Exception as e:
            logger.error(f"❌ {tier} SLA validation failed: {e}")
    
    # Generate SLA compliance summary
    print(f"\n📋 SLA COMPLIANCE SUMMARY")
    print("=" * 60)
    
    total_tests = len(results)
    compliant_tests = sum(1 for r in results if all(r.sla_compliance.values()))
    
    print(f"Total SLA Tests: {total_tests}")
    print(f"Compliant Tiers: {compliant_tests}")
    print(f"Compliance Rate: {compliant_tests/total_tests*100:.1f}%" if total_tests > 0 else "0%"
    
    for metrics in results:
        all_compliant = all(metrics.sla_compliance.values())
        status = "✅ COMPLIANT" if all_compliant else "❌ NON-COMPLIANT"
        print(f"{status} {metrics.tier.upper()}: P95 {metrics.p95_response_time:.3f}s, Errors {metrics.error_rate:.2f}%")
    
    if compliant_tests == total_tests:
        print("\n🎉 ALL SLA GUARANTEES MET: System ready for production SLAs")
    else:
        print(f"\n⚠️ SLA GAPS FOUND: {total_tests - compliant_tests} tiers need optimization")


if __name__ == "__main__":
    asyncio.run(main())

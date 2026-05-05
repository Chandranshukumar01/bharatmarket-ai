#!/usr/bin/env python3
"""
P4 Enterprise Load & Stress Testing

NON-NEGOTIABLE: Proves 1000+ users claim with real traffic patterns.
Tests sustained load, spike handling, and queue backlog behavior.

Usage:
    python tests/enterprise/load_stress_test.py --scenario=sustained
    python tests/enterprise/load_stress_test.py --scenario=spike
    python tests/enterprise/load_stress_test.py --scenario=backlog
"""

import asyncio
import aiohttp
import time
import json
import random
import argparse
import statistics
from typing import List, Dict, Any, Tuple
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class LoadTestResult:
    """Load test result metrics."""
    scenario: str
    total_requests: int
    successful_requests: int
    failed_requests: int
    avg_response_time: float
    p95_response_time: float
    p99_response_time: float
    requests_per_second: float
    error_rate: float
    duration: float
    queue_depth_samples: List[int]


class EnterpriseLoadTester:
    """Enterprise-grade load tester for P4 architecture."""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.api_key = "test_api_key_for_local_testing_12345"
        self.results: List[LoadTestResult] = []
        
        # Realistic campaign data patterns
        self.campaign_patterns = [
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
            },
            {
                "city": "hyderabad",
                "business_type": "clothing",
                "festival": "ramzan_2024",
                "budget": 30000,
                "languages": ["telugu", "english"],
                "channels": ["whatsapp"],
                "tone": "traditional"
            }
        ]
    
    async def make_request(self, session: aiohttp.ClientSession, pattern: Dict[str, Any]) -> Tuple[float, bool, str]:
        """Make a single campaign generation request."""
        start_time = time.time()
        
        try:
            async with session.post(
                f"{self.base_url}/api/v1/campaigns/generate",
                json=pattern,
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": self.api_key
                },
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                response_time = time.time() - start_time
                success = response.status == 200
                
                if success:
                    result = await response.json()
                    # Verify async response structure
                    if "task_id" not in result:
                        return response_time, False, "Missing task_id in response"
                    return response_time, True, "Success"
                else:
                    error_text = await response.text()
                    return response_time, False, f"HTTP {response.status}: {error_text[:100]}"
                    
        except asyncio.TimeoutError:
            return time.time() - start_time, False, "Timeout"
        except Exception as e:
            return time.time() - start_time, False, f"Exception: {str(e)[:50]}"
    
    async def get_queue_depth(self) -> int:
        """Get current queue depth from Redis metrics."""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/metrics") as response:
                    if response.status == 200:
                        metrics_text = await response.text()
                        # Parse queue depth from metrics (simplified)
                        for line in metrics_text.split('\n'):
                            if 'celery_queue_length' in line and 'campaigns' in line:
                                return int(line.split()[-1])
            return 0
        except:
            return 0
    
    async def sustained_load_test(self, concurrent_users: int = 500, duration: int = 3600) -> LoadTestResult:
        """
        Sustained Load Test: 500 RPS for 1 hour.
        
        Goal: Prove system can handle continuous high load without degradation.
        """
        logger.info(f"🚀 Starting sustained load test: {concurrent_users} users for {duration}s")
        
        start_time = time.time()
        response_times = []
        errors = []
        queue_depths = []
        
        async with aiohttp.ClientSession() as session:
            tasks = []
            
            # Create continuous request generators
            async def request_generator():
                nonlocal response_times, errors, queue_depths
                
                while time.time() - start_time < duration:
                    pattern = random.choice(self.campaign_patterns)
                    resp_time, success, error_msg = await self.make_request(session, pattern)
                    
                    response_times.append(resp_time)
                    if not success:
                        errors.append(error_msg)
                    
                    # Sample queue depth every 10 seconds
                    if len(response_times) % 100 == 0:
                        queue_depth = await self.get_queue_depth()
                        queue_depths.append(queue_depth)
                    
                    # Rate limiting: 1 request per second per user
                    await asyncio.sleep(1)
            
            # Launch concurrent users
            for _ in range(concurrent_users):
                tasks.append(asyncio.create_task(request_generator()))
            
            # Wait for all to complete
            await asyncio.gather(*tasks, return_exceptions=True)
        
        total_duration = time.time() - start_time
        return self._calculate_metrics("sustained_load", response_times, errors, total_duration, queue_depths)
    
    async def spike_test(self, max_users: int = 1000, ramp_up_time: int = 30) -> LoadTestResult:
        """
        Spike Test: 0 → 1000 users in 30 seconds.
        
        Goal: Validate system handles sudden traffic spikes without crashing.
        """
        logger.info(f"⚡ Starting spike test: 0 → {max_users} users in {ramp_up_time}s")
        
        start_time = time.time()
        response_times = []
        errors = []
        queue_depths = []
        active_users = 0
        
        async with aiohttp.ClientSession() as session:
            tasks = []
            
            async def request_generator(user_id: int):
                nonlocal response_times, errors, queue_depths
                
                # Make requests for 2 minutes
                end_time = time.time() + 120
                
                while time.time() < end_time:
                    pattern = random.choice(self.campaign_patterns)
                    resp_time, success, error_msg = await self.make_request(session, pattern)
                    
                    response_times.append(resp_time)
                    if not success:
                        errors.append(error_msg)
                    
                    # Sample queue depth
                    if user_id == 0:  # Only one user samples queue depth
                        queue_depth = await self.get_queue_depth()
                        queue_depths.append(queue_depth)
                    
                    await asyncio.sleep(0.5)  # 2 RPS per user during spike
            
            # Ramp up users gradually
            users_per_second = max_users / ramp_up_time
            
            for i in range(max_users):
                task = asyncio.create_task(request_generator(i))
                tasks.append(task)
                active_users += 1
                
                logger.info(f"Ramping up: {active_users}/{max_users} users active")
                await asyncio.sleep(1 / users_per_second)
            
            # Wait for spike to complete
            await asyncio.gather(*tasks, return_exceptions=True)
        
        total_duration = time.time() - start_time
        return self._calculate_metrics("spike_test", response_times, errors, total_duration, queue_depths)
    
    async def queue_backlog_test(self, initial_backlog: int = 1000) -> LoadTestResult:
        """
        Queue Backlog Test: System behavior under queue pressure.
        
        Goal: Validate queue processing and SLA guarantees under backlog.
        """
        logger.info(f"📋 Starting queue backlog test: {initial_backlog} initial backlog")
        
        start_time = time.time()
        response_times = []
        errors = []
        queue_depths = []
        
        async with aiohttp.ClientSession() as session:
            # First, create a large backlog
            logger.info("Creating initial backlog...")
            backlog_tasks = []
            
            for i in range(initial_backlog):
                pattern = random.choice(self.campaign_patterns)
                task = asyncio.create_task(self.make_request(session, pattern))
                backlog_tasks.append(task)
                
                if i % 100 == 0:
                    logger.info(f"Backlog creation: {i}/{initial_backlog}")
            
            # Wait for initial backlog submission
            await asyncio.gather(*backlog_tasks, return_exceptions=True)
            
            # Monitor queue processing
            monitor_duration = 600  # 10 minutes
            monitor_start = time.time()
            
            while time.time() - monitor_start < monitor_duration:
                # Submit new requests at normal rate
                normal_tasks = []
                for _ in range(50):  # 50 concurrent normal requests
                    pattern = random.choice(self.campaign_patterns)
                    task = asyncio.create_task(self.make_request(session, pattern))
                    normal_tasks.append(task)
                
                normal_results = await asyncio.gather(*normal_tasks, return_exceptions=True)
                
                for result in normal_results:
                    if isinstance(result, tuple):
                        resp_time, success, error_msg = result
                        response_times.append(resp_time)
                        if not success:
                            errors.append(error_msg)
                
                # Sample queue depth
                queue_depth = await self.get_queue_depth()
                queue_depths.append(queue_depth)
                logger.info(f"Queue depth: {queue_depth}, Errors: {len(errors)}")
                
                await asyncio.sleep(10)  # Sample every 10 seconds
        
        total_duration = time.time() - start_time
        return self._calculate_metrics("queue_backlog", response_times, errors, total_duration, queue_depths)
    
    def _calculate_metrics(self, scenario: str, response_times: List[float], errors: List[str], 
                          duration: float, queue_depths: List[int]) -> LoadTestResult:
        """Calculate test metrics from raw data."""
        
        if not response_times:
            return LoadTestResult(
                scenario=scenario,
                total_requests=0,
                successful_requests=0,
                failed_requests=0,
                avg_response_time=0,
                p95_response_time=0,
                p99_response_time=0,
                requests_per_second=0,
                error_rate=100.0,
                duration=duration,
                queue_depth_samples=[]
            )
        
        total_requests = len(response_times)
        successful_requests = total_requests - len(errors)
        failed_requests = len(errors)
        
        # Calculate percentiles
        sorted_times = sorted(response_times)
        p95_index = int(0.95 * len(sorted_times))
        p99_index = int(0.99 * len(sorted_times))
        
        return LoadTestResult(
            scenario=scenario,
            total_requests=total_requests,
            successful_requests=successful_requests,
            failed_requests=failed_requests,
            avg_response_time=statistics.mean(response_times),
            p95_response_time=sorted_times[p95_index] if p95_index < len(sorted_times) else max(sorted_times),
            p99_response_time=sorted_times[p99_index] if p99_index < len(sorted_times) else max(sorted_times),
            requests_per_second=total_requests / duration if duration > 0 else 0,
            error_rate=(failed_requests / total_requests * 100) if total_requests > 0 else 0,
            duration=duration,
            queue_depth_samples=queue_depths
        )
    
    def print_results(self, result: LoadTestResult):
        """Print detailed test results."""
        print(f"\n📊 {result.scenario.upper()} TEST RESULTS")
        print("=" * 60)
        print(f"Duration: {result.duration:.2f}s")
        print(f"Total Requests: {result.total_requests}")
        print(f"Successful: {result.successful_requests}")
        print(f"Failed: {result.failed_requests}")
        print(f"Success Rate: {100 - result.error_rate:.2f}%")
        print(f"Requests/Second: {result.requests_per_second:.2f}")
        print(f"Average Response Time: {result.avg_response_time:.3f}s")
        print(f"P95 Response Time: {result.p95_response_time:.3f}s")
        print(f"P99 Response Time: {result.p99_response_time:.3f}s")
        
        if result.queue_depth_samples:
            avg_queue_depth = statistics.mean(result.queue_depth_samples)
            max_queue_depth = max(result.queue_depth_samples)
            print(f"Average Queue Depth: {avg_queue_depth:.1f}")
            print(f"Maximum Queue Depth: {max_queue_depth}")
        
        # SLA Validation
        print(f"\n🎯 SLA VALIDATION")
        if result.p95_response_time <= 0.2:  # 200ms P95 target
            print("✅ P95 Response Time SLA MET (<200ms)")
        else:
            print(f"❌ P95 Response Time SLA VIOLATED ({result.p95_response_time:.3f}s > 200ms)")
        
        if result.error_rate <= 1.0:  # 1% error rate target
            print("✅ Error Rate SLA MET (<1%)")
        else:
            print(f"❌ Error Rate SLA VIOLATED ({result.error_rate:.2f}% > 1%)")
        
        if result.requests_per_second >= 500:  # 500 RPS target
            print("✅ Throughput SLA MET (≥500 RPS)")
        else:
            print(f"❌ Throughput SLA VIOLATED ({result.requests_per_second:.2f} RPS < 500)")


async def main():
    """Main load testing entry point."""
    parser = argparse.ArgumentParser(description="P4 Enterprise Load Testing")
    parser.add_argument("--scenario", choices=["sustained", "spike", "backlog", "all"], 
                       default="sustained", help="Test scenario to run")
    parser.add_argument("--base-url", default="http://localhost:8000", 
                       help="Base URL for testing")
    parser.add_argument("--concurrent-users", type=int, default=500,
                       help="Concurrent users for sustained test")
    parser.add_argument("--duration", type=int, default=300,
                       help="Duration in seconds for sustained test")
    
    args = parser.parse_args()
    
    tester = EnterpriseLoadTester(args.base_url)
    
    print("🚀 P4 Enterprise Load & Stress Testing")
    print("Proving 1000+ users claim with real traffic patterns")
    print("=" * 60)
    
    if args.scenario == "all":
        # Run all scenarios
        scenarios = [
            ("sustained", lambda: tester.sustained_load_test(args.concurrent_users, args.duration)),
            ("spike", lambda: tester.spike_test()),
            ("backlog", lambda: tester.queue_backlog_test())
        ]
        
        for scenario_name, scenario_func in scenarios:
            print(f"\n🔄 Running {scenario_name} test...")
            try:
                result = await scenario_func()
                tester.print_results(result)
                tester.results.append(result)
            except Exception as e:
                print(f"❌ {scenario_name} test failed: {e}")
    else:
        # Run specific scenario
        if args.scenario == "sustained":
            result = await tester.sustained_load_test(args.concurrent_users, args.duration)
        elif args.scenario == "spike":
            result = await tester.spike_test()
        elif args.scenario == "backlog":
            result = await tester.queue_backlog_test()
        
        tester.print_results(result)
        tester.results.append(result)
    
    # Generate summary report
    print(f"\n📋 ENTERPRISE LOAD TEST SUMMARY")
    print("=" * 60)
    
    for result in tester.results:
        status = "✅ PASS" if (result.error_rate < 1.0 and result.p95_response_time <= 0.2) else "❌ FAIL"
        print(f"{status} {result.scenario}: {result.requests_per_second:.1f} RPS, P95: {result.p95_response_time:.3f}s")


if __name__ == "__main__":
    asyncio.run(main())

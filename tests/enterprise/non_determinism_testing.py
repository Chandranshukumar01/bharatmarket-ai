#!/usr/bin/env python3
"""
Non-Determinism Testing - Race Conditions & Retry Storms

These are the REAL killers in distributed systems.
Only appear when systems run repeatedly under varying failure conditions.

Tests:
- Race conditions in concurrent requests
- Retry storms under failure
- Cascading failures
- Out-of-order execution
- Duplicate request handling

Usage:
    python tests/enterprise/non_determinism_testing.py --test=race_conditions
    python tests/enterprise/non_determinism_testing.py --test=all --iterations=10
"""

import asyncio
import aiohttp
import time
import json
import random
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Any, Tuple, Set
from dataclasses import dataclass
import logging
from collections import defaultdict, Counter

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class NonDeterministicResult:
    """Result of non-determinism test."""
    test_name: str
    iterations: int
    race_conditions_detected: int
    duplicate_requests: int
    retry_storms_detected: int
    cascading_failures: int
    data_consistency_issues: int
    system_stability: float
    evidence: Dict[str, Any]


class NonDeterminismTester:
    """Tests for non-deterministic behavior in distributed systems."""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.api_key = "test_api_key_for_local_testing_12345"
        
        # Test payloads designed to trigger race conditions
        self.race_payloads = [
            {
                "city": "mumbai",
                "business_type": "jewelry", 
                "festival": "diwali_2024",
                "budget": 25000,
                "languages": ["hindi"],
                "channels": ["whatsapp"],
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
            }
        ]
    
    async def test_race_conditions(self, iterations: int = 5) -> NonDeterministicResult:
        """
        Test for race conditions in concurrent requests.
        
        Race conditions occur when multiple threads/processes access shared resources
        without proper synchronization, leading to inconsistent results.
        """
        logger.info(f"🏁 Testing race conditions ({iterations} iterations)...")
        
        race_conditions = 0
        duplicate_requests = 0
        task_ids = set()
        response_times = []
        errors = []
        
        for iteration in range(iterations):
            logger.info(f"Race condition test iteration {iteration + 1}/{iterations}")
            
            # Launch 100 concurrent requests simultaneously
            concurrent_requests = 100
            tasks = []
            
            async def make_concurrent_request(request_id: int):
                start_time = time.time()
                
                try:
                    async with aiohttp.ClientSession() as session:
                        async with session.post(
                            f"{self.base_url}/api/v1/campaigns/generate",
                            json=self.race_payloads[iteration % len(self.race_payloads)],
                            headers={
                                "Content-Type": "application/json",
                                "x-api-key": self.api_key,
                                "X-Request-ID": f"race_test_{iteration}_{request_id}"
                            },
                            timeout=aiohttp.ClientTimeout(total=30)
                        ) as response:
                            response_time = time.time() - start_time
                            
                            if response.status == 200:
                                result = await response.json()
                                task_id = result.get("task_id", "")
                                
                                # Check for duplicate task IDs (race condition indicator)
                                if task_id in task_ids:
                                    duplicate_requests += 1
                                    logger.warning(f"Duplicate task ID detected: {task_id}")
                                else:
                                    task_ids.add(task_id)
                                
                                response_times.append(response_time)
                                return True, task_id, response_time
                            else:
                                errors.append(f"HTTP {response.status}")
                                return False, None, response_time
                                
                except Exception as e:
                    errors.append(str(e))
                    return False, None, time.time() - start_time
            
            # Launch all requests simultaneously
            for i in range(concurrent_requests):
                tasks.append(make_concurrent_request(i))
            
            # Wait for all to complete
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Analyze results for race conditions
            successful_results = [r for r in results if isinstance(r, tuple) and r[0]]
            
            # Check for inconsistent response times (potential race condition)
            if len(successful_results) > 10:
                avg_time = sum(r[2] for r in successful_results) / len(successful_results)
                outliers = sum(1 for r in successful_results if abs(r[2] - avg_time) > avg_time * 2)
                
                if outliers > len(successful_results) * 0.1:  # More than 10% outliers
                    race_conditions += outliers
                    logger.warning(f"Response time outliers detected: {outliers}/{len(successful_results)}")
            
            # Small delay between iterations
            await asyncio.sleep(2)
        
        # Calculate system stability
        total_requests = iterations * 100
        successful_requests = total_requests - len(errors)
        system_stability = (successful_requests / total_requests * 100) if total_requests > 0 else 0
        
        return NonDeterministicResult(
            test_name="race_conditions",
            iterations=iterations,
            race_conditions_detected=race_conditions,
            duplicate_requests=duplicate_requests,
            retry_storms_detected=0,
            cascading_failures=0,
            data_consistency_issues=duplicate_requests,
            system_stability=system_stability,
            evidence={
                "total_requests": total_requests,
                "successful_requests": successful_requests,
                "unique_task_ids": len(task_ids),
                "duplicate_rate": duplicate_requests / total_requests * 100 if total_requests > 0 else 0,
                "error_details": errors[:10]  # First 10 errors
            }
        )
    
    async def test_retry_storms(self, iterations: int = 3) -> NonDeterministicResult:
        """
        Test for retry storms under failure conditions.
        
        Retry storms occur when many clients retry simultaneously, overwhelming the system.
        """
        logger.info(f"🌪️ Testing retry storms ({iterations} iterations)...")
        
        retry_storms = 0
        cascading_failures = 0
        response_times = []
        errors = []
        
        for iteration in range(iterations):
            logger.info(f"Retry storm test iteration {iteration + 1}/{iterations}")
            
            # Simulate failure conditions that trigger retries
            storm_requests = 200
            
            async def make_retry_request(request_id: int):
                start_time = time.time()
                
                # Use invalid API key to trigger authentication failures
                invalid_api_key = f"invalid_key_{request_id}"
                
                try:
                    async with aiohttp.ClientSession() as session:
                        async with session.post(
                            f"{self.base_url}/api/v1/campaigns/generate",
                            json=self.race_payloads[0],
                            headers={
                                "Content-Type": "application/json",
                                "x-api-key": invalid_api_key,
                                "X-Retry-Count": str(request_id % 5)  # Simulate retry attempts
                            },
                            timeout=aiohttp.ClientTimeout(total=5)  # Short timeout to force retries
                        ) as response:
                            response_time = time.time() - start_time
                            
                            if response.status == 200:
                                return True, response_time
                            else:
                                errors.append(f"Request {request_id}: HTTP {response.status}")
                                return False, response_time
                                
                except asyncio.TimeoutError:
                    errors.append(f"Request {request_id}: Timeout")
                    return False, time.time() - start_time
                except Exception as e:
                    errors.append(f"Request {request_id}: {str(e)[:50]}")
                    return False, time.time() - start_time
            
            # Launch retry storm
            tasks = []
            for i in range(storm_requests):
                tasks.append(make_retry_request(i))
            
            # Measure response time distribution
            storm_start = time.time()
            results = await asyncio.gather(*tasks, return_exceptions=True)
            storm_duration = time.time() - storm_start
            
            # Analyze for retry storm indicators
            successful_results = [r for r in results if isinstance(r, tuple) and r[0]]
            failed_results = [r for r in results if isinstance(r, tuple) and not r[0]]
            
            # High failure rate indicates retry storm
            failure_rate = len(failed_results) / len(results) * 100 if results else 0
            if failure_rate > 80:  # More than 80% failures
                retry_storms += 1
                logger.warning(f"Retry storm detected: {failure_rate:.1f}% failure rate")
            
            # Check for cascading failures (increasing failure rate over time)
            if len(results) > 50:
                first_half = results[:len(results)//2]
                second_half = results[len(results)//2:]
                
                first_half_failures = sum(1 for r in first_half if isinstance(r, tuple) and not r[0])
                second_half_failures = sum(1 for r in second_half if isinstance(r, tuple) and not r[0])
                
                first_half_rate = first_half_failures / len(first_half) * 100
                second_half_rate = second_half_failures / len(second_half) * 100
                
                if second_half_rate > first_half_rate * 1.2:  # 20% increase in failures
                    cascading_failures += 1
                    logger.warning(f"Cascading failure detected: {first_half_rate:.1f}% → {second_half_rate:.1f}%")
            
            await asyncio.sleep(3)
        
        total_requests = iterations * storm_requests
        successful_requests = sum(1 for r in results if isinstance(r, tuple) and r[0])
        system_stability = (successful_requests / total_requests * 100) if total_requests > 0 else 0
        
        return NonDeterministicResult(
            test_name="retry_storms",
            iterations=iterations,
            race_conditions_detected=0,
            duplicate_requests=0,
            retry_storms_detected=retry_storms,
            cascading_failures=cascading_failures,
            data_consistency_issues=0,
            system_stability=system_stability,
            evidence={
                "total_requests": total_requests,
                "successful_requests": successful_requests,
                "failure_rate": (total_requests - successful_requests) / total_requests * 100 if total_requests > 0 else 0,
                "storm_duration_avg": storm_duration / iterations if iterations > 0 else 0
            }
        )
    
    async def test_duplicate_requests(self, iterations: int = 5) -> NonDeterministicResult:
        """
        Test for duplicate request handling and idempotency.
        
        Duplicate requests should not create duplicate campaigns or cause inconsistencies.
        """
        logger.info(f"🔄 Testing duplicate request handling ({iterations} iterations)...")
        
        duplicate_requests = 0
        data_consistency_issues = 0
        campaign_results = defaultdict(list)
        
        for iteration in range(iterations):
            logger.info(f"Duplicate request test iteration {iteration + 1}/{iterations}")
            
            # Send identical requests multiple times
            identical_payload = self.race_payloads[0]
            duplicate_count = 20
            
            async def make_identical_request(request_id: int):
                try:
                    async with aiohttp.ClientSession() as session:
                        async with session.post(
                            f"{self.base_url}/api/v1/campaigns/generate",
                            json=identical_payload,
                            headers={
                                "Content-Type": "application/json",
                                "x-api-key": self.api_key,
                                "X-Idempotency-Key": f"test_key_{iteration}"  # Same idempotency key
                            },
                            timeout=aiohttp.ClientTimeout(total=30)
                        ) as response:
                            if response.status == 200:
                                result = await response.json()
                                task_id = result.get("task_id", "")
                                campaign_id = result.get("campaign_id", f"campaign_{task_id}")
                                return True, task_id, campaign_id
                            else:
                                return False, None, None
                                
                except Exception as e:
                    logger.error(f"Duplicate request error: {e}")
                    return False, None, None
            
            # Send duplicate requests simultaneously
            tasks = []
            for i in range(duplicate_count):
                tasks.append(make_identical_request(i))
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Analyze for proper duplicate handling
            successful_results = [r for r in results if isinstance(r, tuple) and r[0]]
            
            # Extract campaign IDs
            campaign_ids = [r[2] for r in successful_results if r[2]]
            unique_campaigns = set(campaign_ids)
            
            # If idempotency is working, all duplicates should return the same campaign
            if len(unique_campaigns) > 1:
                data_consistency_issues += len(unique_campaigns) - 1
                logger.warning(f"Idempotency violation: {len(unique_campaigns)} different campaigns for identical request")
            
            # Count actual duplicate responses
            campaign_counter = Counter(campaign_ids)
            for campaign_id, count in campaign_counter.items():
                if count > 1:
                    duplicate_requests += count - 1
            
            await asyncio.sleep(2)
        
        total_requests = iterations * duplicate_count
        successful_requests = sum(1 for r in results if isinstance(r, tuple) and r[0])
        system_stability = (successful_requests / total_requests * 100) if total_requests > 0 else 0
        
        return NonDeterministicResult(
            test_name="duplicate_requests",
            iterations=iterations,
            race_conditions_detected=0,
            duplicate_requests=duplicate_requests,
            retry_storms_detected=0,
            cascading_failures=0,
            data_consistency_issues=data_consistency_issues,
            system_stability=system_stability,
            evidence={
                "total_requests": total_requests,
                "successful_requests": successful_requests,
                "duplicate_rate": duplicate_requests / total_requests * 100 if total_requests > 0 else 0,
                "idempotency_violations": data_consistency_issues
            }
        )
    
    async def test_out_of_order_execution(self, iterations: int = 3) -> NonDeterministicResult:
        """
        Test for out-of-order execution and consistency.
        
        In distributed systems, requests may be processed out of order,
        which should not cause data inconsistencies.
        """
        logger.info(f"🔀 Testing out-of-order execution ({iterations} iterations)...")
        
        race_conditions = 0
        data_consistency_issues = 0
        
        for iteration in range(iterations):
            logger.info(f"Out-of-order test iteration {iteration + 1}/{iterations}")
            
            # Send requests with sequence numbers
            sequence_count = 50
            results_with_sequence = []
            
            async def make_sequenced_request(sequence_num: int):
                start_time = time.time()
                
                payload = self.race_payloads[0].copy()
                payload["sequence"] = sequence_num
                payload["timestamp"] = time.time()
                
                try:
                    async with aiohttp.ClientSession() as session:
                        async with session.post(
                            f"{self.base_url}/api/v1/campaigns/generate",
                            json=payload,
                            headers={
                                "Content-Type": "application/json",
                                "x-api-key": self.api_key,
                                "X-Sequence-Number": str(sequence_num)
                            },
                            timeout=aiohttp.ClientTimeout(total=30)
                        ) as response:
                            response_time = time.time() - start_time
                            
                            if response.status == 200:
                                result = await response.json()
                                return True, sequence_num, response_time, result
                            else:
                                return False, sequence_num, response_time, None
                                
                except Exception as e:
                    return False, sequence_num, time.time() - start_time, None
            
            # Send all requests
            tasks = []
            for i in range(sequence_count):
                tasks.append(make_sequenced_request(i))
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Analyze execution order
            successful_results = [r for r in results if isinstance(r, tuple) and r[0]]
            
            # Sort by completion time to check execution order
            completed_results = [(r[1], r[2]) for r in successful_results]
            completed_results.sort(key=lambda x: x[1])  # Sort by completion time
            
            # Check if execution order matches sequence order
            execution_sequence = [r[0] for r in completed_results]
            expected_sequence = list(range(sequence_count))
            
            # Calculate order deviation
            order_mismatches = sum(1 for i, val in enumerate(execution_sequence) if val != expected_sequence[i])
            
            if order_mismatches > sequence_count * 0.1:  # More than 10% out of order
                race_conditions += order_mismatches
                logger.warning(f"Out-of-order execution detected: {order_mismatches}/{sequence_count} requests")
            
            await asyncio.sleep(2)
        
        total_requests = iterations * sequence_count
        successful_requests = len(successful_results)
        system_stability = (successful_requests / total_requests * 100) if total_requests > 0 else 0
        
        return NonDeterministicResult(
            test_name="out_of_order_execution",
            iterations=iterations,
            race_conditions_detected=race_conditions,
            duplicate_requests=0,
            retry_storms_detected=0,
            cascading_failures=0,
            data_consistency_issues=data_consistency_issues,
            system_stability=system_stability,
            evidence={
                "total_requests": total_requests,
                "successful_requests": successful_requests,
                "order_mismatches": race_conditions,
                "execution_disorder_rate": race_conditions / total_requests * 100 if total_requests > 0 else 0
            }
        )
    
    def print_test_result(self, result: NonDeterministicResult):
        """Print detailed non-determinism test results."""
        print(f"\n🎲 NON-DETERMINISM TEST: {result.test_name.upper()}")
        print("=" * 70)
        print(f"Iterations: {result.iterations}")
        print(f"System Stability: {result.system_stability:.2f}%")
        
        print(f"\n🔍 ISSUES DETECTED:")
        issues = [
            ("Race Conditions", result.race_conditions_detected),
            ("Duplicate Requests", result.duplicate_requests),
            ("Retry Storms", result.retry_storms_detected),
            ("Cascading Failures", result.cascading_failures),
            ("Data Consistency Issues", result.data_consistency_issues)
        ]
        
        for issue_name, count in issues:
            if count > 0:
                print(f"  ❌ {issue_name}: {count}")
            else:
                print(f"  ✅ {issue_name}: None")
        
        print(f"\n📊 EVIDENCE:")
        for key, value in result.evidence.items():
            print(f"  {key}: {value}")
        
        print(f"\n🎯 NON-DETERMINISM ASSESSMENT:")
        total_issues = sum([
            result.race_conditions_detected,
            result.duplicate_requests,
            result.retry_storms_detected,
            result.cascading_failures,
            result.data_consistency_issues
        ])
        
        if total_issues == 0:
            print("✅ DETERMINISTIC: No non-deterministic behavior detected")
        elif total_issues <= 5:
            print("⚠️ MINOR ISSUES: Few non-deterministic issues detected")
        else:
            print("❌ HIGHLY NON-DETERMINISTIC: Significant issues found")
        
        return total_issues == 0


async def main():
    """Main non-determinism testing entry point."""
    parser = argparse.ArgumentParser(description="Non-Determinism Testing")
    parser.add_argument("--test", choices=["race_conditions", "retry_storms", "duplicate_requests", "out_of_order", "all"], 
                       default="race_conditions", help="Test to run")
    parser.add_argument("--base-url", default="http://localhost:8000", 
                       help="Base URL for testing")
    parser.add_argument("--iterations", type=int, default=5,
                       help="Number of test iterations")
    parser.add_argument("--output", help="Output file for results (JSON)")
    
    args = parser.parse_args()
    
    tester = NonDeterminismTester(args.base_url)
    
    print("🎲 NON-DETERMINISM TESTING")
    print("Testing for race conditions, retry storms, and cascading failures")
    print("=" * 70)
    
    results = []
    
    if args.test == "all":
        tests = ["race_conditions", "retry_storms", "duplicate_requests", "out_of_order"]
    else:
        tests = [args.test]
    
    for test_name in tests:
        print(f"\n🔄 Running {test_name} test...")
        
        try:
            if test_name == "race_conditions":
                result = await tester.test_race_conditions(args.iterations)
            elif test_name == "retry_storms":
                result = await tester.test_retry_storms(args.iterations)
            elif test_name == "duplicate_requests":
                result = await tester.test_duplicate_requests(args.iterations)
            elif test_name == "out_of_order":
                result = await tester.test_out_of_order_execution(args.iterations)
            
            tester.print_test_result(result)
            results.append(result)
            
        except Exception as e:
            logger.error(f"❌ {test_name} test failed: {e}")
    
    # Generate summary
    print(f"\n📋 NON-DETERMINISM TESTING SUMMARY")
    print("=" * 70)
    
    total_issues = sum([
        r.race_conditions_detected + r.duplicate_requests + r.retry_storms_detected + 
        r.cascading_failures + r.data_consistency_issues
        for r in results
    ])
    
    avg_stability = sum(r.system_stability for r in results) / len(results) if results else 0
    
    print(f"Total Tests: {len(results)}")
    print(f"Total Issues Detected: {total_issues}")
    print(f"Average System Stability: {avg_stability:.2f}%")
    
    for result in results:
        issues_count = sum([
            result.race_conditions_detected + result.duplicate_requests + result.retry_storms_detected + 
            result.cascading_failures + result.data_consistency_issues
        ])
        status = "✅ DETERMINISTIC" if issues_count == 0 else "❌ NON-DETERMINISTIC"
        print(f"{status} {result.test_name}: {issues_count} issues")
    
    if total_issues == 0:
        print("\n🎉 SYSTEM IS DETERMINISTIC: No non-deterministic behavior detected")
    else:
        print(f"\n⚠️ SYSTEM HAS NON-DETERMINISTIC ISSUES: {total_issues} issues found")
    
    # Save results if requested
    if args.output:
        results_data = [
            {
                "test_name": r.test_name,
                "iterations": r.iterations,
                "system_stability": r.system_stability,
                "race_conditions_detected": r.race_conditions_detected,
                "duplicate_requests": r.duplicate_requests,
                "retry_storms_detected": r.retry_storms_detected,
                "cascading_failures": r.cascading_failures,
                "data_consistency_issues": r.data_consistency_issues,
                "evidence": r.evidence
            }
            for r in results
        ]
        
        with open(args.output, 'w') as f:
            json.dump(results_data, f, indent=2)
        print(f"\n💾 Results saved to {args.output}")


if __name__ == "__main__":
    asyncio.run(main())

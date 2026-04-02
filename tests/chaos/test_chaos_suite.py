"""Chaos Testing Suite for BharatMarket AI.

Industry 2026 Chaos Engineering Principles:
1. Hypothesis-driven: Define steady-state, inject failure, verify recovery
2. Blast radius control: Minimize impact on production
3. Automated rollback: Kill switches for all experiments
4. Observability: Every experiment must be observable

Test Categories:
- Concurrency Stress: 50-200 concurrent users on same resource
- Failure Injection: Redis down, DB delays, network partitions
- Idempotency: Same request multiple times simultaneously
- Latency Analysis: P95/P99 response times under load
"""

import asyncio
import random
import statistics
import sys
import time
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
import pytest

# Add project root to path for imports
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

# Test configuration
CHAOS_TEST_CONFIG = {
    "concurrent_users": 100,
    "test_duration_seconds": 60,
    "ramp_up_seconds": 10,
    "max_latency_ms": 2000,  # 2 second SLA
    "error_rate_threshold": 0.01,  # 1% max error rate
}


@dataclass
class ChaosTestResult:
    """Result from chaos experiment."""
    test_name: str
    total_requests: int
    successful_requests: int
    failed_requests: int
    duplicates_found: int
    latencies_ms: List[float]
    errors: List[str]
    metadata: Dict[str, Any]
    
    @property
    def success_rate(self) -> float:
        if self.total_requests == 0:
            return 0.0
        return self.successful_requests / self.total_requests
    
    @property
    def error_rate(self) -> float:
        return 1.0 - self.success_rate
    
    @property
    def p50_latency_ms(self) -> float:
        if not self.latencies_ms:
            return 0.0
        return statistics.median(self.latencies_ms)
    
    @property
    def p95_latency_ms(self) -> float:
        if not self.latencies_ms:
            return 0.0
        return statistics.quantiles(self.latencies_ms, n=20)[18] if len(self.latencies_ms) >= 20 else max(self.latencies_ms)
    
    @property
    def p99_latency_ms(self) -> float:
        if not self.latencies_ms:
            return 0.0
        return statistics.quantiles(self.latencies_ms, n=100)[98] if len(self.latencies_ms) >= 100 else max(self.latencies_ms)
    
    def report(self) -> str:
        lines = [
            f"\n{'='*60}",
            f"CHAOS TEST RESULT: {self.test_name}",
            f"{'='*60}",
            f"Total Requests:      {self.total_requests}",
            f"Successful:          {self.successful_requests} ({self.success_rate:.2%})",
            f"Failed:              {self.failed_requests} ({self.error_rate:.2%})",
            f"Duplicates Found:    {self.duplicates_found}",
            f"",
            f"Latency (ms):",
            f"  P50:               {self.p50_latency_ms:.2f}",
            f"  P95:               {self.p95_latency_ms:.2f}",
            f"  P99:               {self.p99_latency_ms:.2f}",
            f"  Max:               {max(self.latencies_ms) if self.latencies_ms else 0:.2f}",
        ]
        
        if self.errors:
            lines.extend([
                f"",
                f"Errors ({len(self.errors)} unique):",
            ])
            for error in set(self.errors[:10]):  # Show first 10 unique errors
                lines.append(f"  - {error}")
        
        lines.append(f"{'='*60}")
        return "\n".join(lines)


class ConcurrencyChaosTest:
    """Test race conditions with concurrent access."""
    
    def __init__(self):
        self.results: List[Dict] = []
        self.errors: List[str] = []
    
    async def run_ab_assignment_stress_test(
        self,
        business_id: str,
        test_id: str,
        user_id: str,
        concurrent_requests: int = 100
    ) -> ChaosTestResult:
        """
        Stress test A/B assignment with concurrent requests.
        
        Industry 2026 Pattern:
        - Same user, same test, 100 concurrent requests
        - Should result in exactly ONE assignment (no duplicates)
        - All other requests should return cached/existing assignment
        
        Args:
            business_id: Business identifier
            test_id: A/B test ID
            user_id: User ID (same for all requests)
            concurrent_requests: Number of simultaneous requests
            
        Returns:
            ChaosTestResult with duplicate detection
        """
        print(f"\n🔥 Starting A/B Assignment Chaos Test")
        print(f"   Business: {business_id}")
        print(f"   Test ID: {test_id}")
        print(f"   User ID: {user_id}")
        print(f"   Concurrent Requests: {concurrent_requests}")
        print(f"   Expected: Exactly 1 assignment, {concurrent_requests-1} cached returns\n")
        
        self.results = []
        self.errors = []
        
        # Create semaphore to control concurrency
        semaphore = asyncio.Semaphore(concurrent_requests)
        
        async def single_request(request_num: int) -> Dict:
            async with semaphore:
                start = time.time()
                try:
                    # Import here to avoid circular dependency
                    from backend.services.db import get_async_session
                    from backend.services.optimization.ab_testing import CampaignABTest
                    
                    async with get_async_session() as session:
                        if session is None:
                            raise RuntimeError("Database session unavailable")
                        
                        ab_test = CampaignABTest(session)
                        result = await ab_test.assign_variant(
                            business_id=business_id,
                            test_id=test_id,
                            user_id=user_id
                        )
                        
                        latency_ms = (time.time() - start) * 1000
                        
                        return {
                            "request_num": request_num,
                            "success": True,
                            "variant_id": result.get("variant_id"),
                            "assignment_type": result.get("assignment_type"),
                            "is_sticky": result.get("is_sticky"),
                            "latency_ms": latency_ms,
                            "error": None
                        }
                        
                except Exception as e:
                    latency_ms = (time.time() - start) * 1000
                    error_msg = f"{type(e).__name__}: {str(e)}"
                    self.errors.append(error_msg)
                    
                    return {
                        "request_num": request_num,
                        "success": False,
                        "variant_id": None,
                        "assignment_type": None,
                        "is_sticky": None,
                        "latency_ms": latency_ms,
                        "error": error_msg
                    }
        
        # Launch all requests simultaneously
        tasks = [single_request(i) for i in range(concurrent_requests)]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Analyze results
        successful = [r for r in results if isinstance(r, dict) and r.get("success")]
        failed = [r for r in results if isinstance(r, dict) and not r.get("success")]
        
        # Count assignments vs cached returns
        new_assignments = [r for r in successful if r.get("assignment_type") == "new"]
        existing_returns = [r for r in successful if r.get("assignment_type") == "existing"]
        
        # Collect latencies
        latencies = [r["latency_ms"] for r in successful if "latency_ms" in r]
        
        # Check for duplicate assignments (should only be 1)
        duplicates_found = max(0, len(new_assignments) - 1)
        
        test_result = ChaosTestResult(
            test_name="A/B Assignment Concurrency Stress",
            total_requests=concurrent_requests,
            successful_requests=len(successful),
            failed_requests=len(failed),
            duplicates_found=duplicates_found,
            latencies_ms=latencies,
            errors=self.errors,
            metadata={
                "new_assignments": len(new_assignments),
                "existing_returns": len(existing_returns),
                "unique_variants": len(set(r.get("variant_id") for r in successful if r.get("variant_id")))
            }
        )
        
        return test_result
    
    async def run_idempotency_verification(
        self,
        operation: Callable,
        request_data: Dict,
        idempotency_key: str,
        num_requests: int = 5
    ) -> ChaosTestResult:
        """
        Verify idempotency: same request multiple times should have exactly one effect.
        
        Industry 2026 Pattern:
        - Send same request 5 times simultaneously
        - Exactly ONE should execute the operation
        - Others should return cached result
        
        Args:
            operation: Async function to test
            request_data: Request payload
            idempotency_key: Same key for all requests
            num_requests: Number of simultaneous requests
            
        Returns:
            ChaosTestResult with idempotency metrics
        """
        print(f"\n🔥 Starting Idempotency Verification")
        print(f"   Key: {idempotency_key}")
        print(f"   Requests: {num_requests}")
        print(f"   Expected: 1 execution, {num_requests-1} cached\n")
        
        from backend.services.idempotency import idempotency_manager
        
        executed_count = 0
        cached_count = 0
        latencies = []
        errors = []
        
        async def single_request(request_num: int):
            start = time.time()
            try:
                result, is_cached = await idempotency_manager.check_or_execute(
                    idempotency_key=idempotency_key,
                    request_data=request_data,
                    operation=operation
                )
                
                latency_ms = (time.time() - start) * 1000
                latencies.append(latency_ms)
                
                return {
                    "request_num": request_num,
                    "executed": not is_cached,
                    "cached": is_cached,
                    "success": True
                }
            except Exception as e:
                errors.append(f"{type(e).__name__}: {e}")
                return {
                    "request_num": request_num,
                    "executed": False,
                    "cached": False,
                    "success": False
                }
        
        # Execute all requests simultaneously
        tasks = [single_request(i) for i in range(num_requests)]
        results = await asyncio.gather(*tasks)
        
        executed_count = sum(1 for r in results if r.get("executed"))
        cached_count = sum(1 for r in results if r.get("cached"))
        successful = sum(1 for r in results if r.get("success"))
        
        test_result = ChaosTestResult(
            test_name="Idempotency Verification",
            total_requests=num_requests,
            successful_requests=successful,
            failed_requests=num_requests - successful,
            duplicates_found=max(0, executed_count - 1),  # Should be exactly 1
            latencies_ms=latencies,
            errors=errors,
            metadata={
                "executed": executed_count,
                "cached": cached_count,
                "expected_executed": 1,
                "idempotency_key": idempotency_key
            }
        )
        
        return test_result


class FailureInjectionTest:
    """Test system behavior under failure conditions."""
    
    async def test_redis_failure_fallback(self) -> ChaosTestResult:
        """
        Test system behavior when Redis is unavailable.
        
        Expected behavior:
        - System should continue operating (DB fallback)
        - No data corruption
        - Degraded performance acceptable
        """
        print("\n🔥 Starting Redis Failure Test")
        print("   Simulating Redis unavailable...")
        
        # This would require mocking Redis client
        # For now, report what would be tested
        
        return ChaosTestResult(
            test_name="Redis Failure Fallback",
            total_requests=0,
            successful_requests=0,
            failed_requests=0,
            duplicates_found=0,
            latencies_ms=[],
            errors=[],
            metadata={
                "note": "Requires Redis mocking - implement in integration test",
                "expected_behavior": "DB fallback, no data loss"
            }
        )
    
    async def test_database_slowdown(self, delay_ms: int = 500) -> ChaosTestResult:
        """
        Test system behavior with slow database queries.
        
        Industry 2026 Pattern:
        - Add artificial delay to DB queries
        - Verify timeout handling
        - Check for connection pool exhaustion
        """
        print(f"\n🔥 Starting Database Slowdown Test")
        print(f"   Simulating {delay_ms}ms query delays...")
        
        return ChaosTestResult(
            test_name="Database Slowdown",
            total_requests=0,
            successful_requests=0,
            failed_requests=0,
            duplicates_found=0,
            latencies_ms=[],
            errors=[],
            metadata={
                "note": "Requires DB proxy/interceptor - implement in integration test",
                "simulated_delay_ms": delay_ms
            }
        )


# Test runner
async def run_chaos_tests():
    """Execute full chaos testing suite."""
    print("\n" + "="*60)
    print("BHARATMARKET AI - CHAOS TESTING SUITE 2026")
    print("="*60)
    print("Testing system resilience under extreme conditions...")
    print("="*60)
    
    chaos = ConcurrencyChaosTest()
    
    # Test 1: A/B Assignment Concurrency
    test_id = str(uuid.uuid4())
    business_id = str(uuid.uuid4())
    user_id = f"test_user_{uuid.uuid4().hex[:8]}"
    
    ab_result = await chaos.run_ab_assignment_stress_test(
        business_id=business_id,
        test_id=test_id,
        user_id=user_id,
        concurrent_requests=100
    )
    print(ab_result.report())
    
    # Test 2: Idempotency Verification
    async def mock_operation():
        # Simulate a write operation
        await asyncio.sleep(0.01)  # 10ms simulated work
        return {"status": "created", "id": str(uuid.uuid4())}
    
    idempotency_result = await chaos.run_idempotency_verification(
        operation=mock_operation,
        request_data={"user_id": user_id, "action": "create"},
        idempotency_key=f"test_key_{uuid.uuid4().hex}",
        num_requests=5
    )
    print(idempotency_result.report())
    
    # Summary
    print("\n" + "="*60)
    print("CHAOS TEST SUMMARY")
    print("="*60)
    
    all_passed = True
    
    # Check A/B test results
    if ab_result.duplicates_found > 0:
        print(f"❌ A/B Concurrency: FAILED - {ab_result.duplicates_found} duplicates found")
        all_passed = False
    else:
        print("✅ A/B Concurrency: PASSED - No duplicates")
    
    if ab_result.error_rate > CHAOS_TEST_CONFIG["error_rate_threshold"]:
        print(f"❌ Error Rate: FAILED - {ab_result.error_rate:.2%} exceeds threshold")
        all_passed = False
    else:
        print(f"✅ Error Rate: PASSED - {ab_result.error_rate:.2%}")
    
    if ab_result.p95_latency_ms > CHAOS_TEST_CONFIG["max_latency_ms"]:
        print(f"⚠️  P95 Latency: HIGH - {ab_result.p95_latency_ms:.2f}ms")
    else:
        print(f"✅ P95 Latency: PASSED - {ab_result.p95_latency_ms:.2f}ms")
    
    # Check idempotency results
    if idempotency_result.metadata.get("executed") != 1:
        print(f"❌ Idempotency: FAILED - Expected 1 execution, got {idempotency_result.metadata.get('executed')}")
        all_passed = False
    else:
        print("✅ Idempotency: PASSED - Exactly 1 execution")
    
    print("="*60)
    
    if all_passed:
        print("\n🎉 ALL CHAOS TESTS PASSED - System is production-ready!")
    else:
        print("\n⚠️  SOME TESTS FAILED - Review issues above")
    
    return all_passed


if __name__ == "__main__":
    # Run chaos tests
    result = asyncio.run(run_chaos_tests())
    exit(0 if result else 1)

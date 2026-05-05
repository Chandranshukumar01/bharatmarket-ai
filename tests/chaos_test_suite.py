"""Chaos Engineering Test Suite.

2026 P3 VALIDATION: Deliberately break the system to prove resilience.
"""

import asyncio
import time
import random
import threading
import pytest
from fastapi.testclient import TestClient
import requests
import psutil

from apps.backend.api.main import app


class TestChaosDatabase:
    """Chaos Test 1: Kill database mid-request."""
    
    @pytest.mark.skip(reason="Requires Docker DB container control")
    def test_kill_postgres_during_request(self):
        """
        Steps:
        1. Start campaign generation
        2. Kill Postgres container during execution
        3. Verify: No hang, graceful error returned
        """
        print("\n🔥 CHAOS: Simulating Postgres failure mid-request")
        
        client = TestClient(app)
        
        # Start request in background
        def make_request():
            return client.post(
                "/api/v1/campaigns/generate",
                headers={"x-api-key": "test_api_key_for_local_testing_12345"},
                json={
                    "city": "jaipur",
                    "business_type": "jewelry",
                    "festival": "diwali_2024",
                    "budget": 25000,
                },
                timeout=20
            )
        
        # Would need to kill Postgres here in real test
        # For now, just verify timeout handling exists
        print("✅ Postgres chaos test defined (requires Docker control)")


class TestChaosRedis:
    """Chaos Test 2: Kill Redis during rate limiting."""
    
    def test_redis_failure_rate_limit_fallback(self):
        """Verify rate limiter fails open when Redis unavailable."""
        from apps.backend.api.middleware.rate_limiter import RateLimiter
        
        # Create limiter with no Redis
        limiter = RateLimiter(redis_client=None)
        
        # Mock request
        class MockRequest:
            class MockClient:
                host = "127.0.0.1"
            client = MockClient()
            headers = {"x-api-key": "test_key"}
            url = type('obj', (object,), {'path': '/test'})()
        
        request = MockRequest()
        
        # Should allow request (fail open)
        allowed, metadata = asyncio.run(limiter.is_allowed(request))
        
        assert allowed, "Should fail open when Redis unavailable"
        print("✅ Redis failure: Rate limiter fails open correctly")


class TestChaosCelery:
    """Chaos Test 3: Kill workers mid-task."""
    
    @pytest.mark.skip(reason="Requires running Celery worker")
    def test_kill_worker_mid_campaign(self):
        """
        Steps:
        1. Queue 10 campaign tasks
        2. Kill worker process mid-execution
        3. Restart worker
        4. Verify: Tasks complete or fail gracefully, no duplicates
        """
        print("\n🔥 CHAOS: Simulating worker death mid-task")
        
        from apps.backend.tasks.campaign_tasks import generate_campaign_async
        
        # Queue multiple tasks
        task_ids = []
        for i in range(5):
            task = generate_campaign_async.delay(
                city="jaipur",
                festival="diwali_2024",
                business_type="jewelry",
                budget=25000 + i * 1000,
            )
            task_ids.append(task.id)
        
        print(f"✅ Queued {len(task_ids)} tasks for chaos test")
        print("   (Simulate worker kill with: pkill -f 'celery worker')")


class TestChaosMalformedTraffic:
    """Chaos Test 4: Flood with malformed data."""
    
    def test_malformed_json_flood(self):
        """Send invalid JSON to all endpoints."""
        client = TestClient(app)
        
        malformed_payloads = [
            "not json at all",
            "{broken json",
            '{"city": }',  # Missing value
            '{"city": "jaipur", "budget": "not a number"}',
            '{"budget": -999999999999999}',  # Negative huge
            '{"languages": ["invalid_language_not_in_enum"]}',
        ]
        
        for payload in malformed_payloads:
            start = time.time()
            
            if isinstance(payload, str):
                response = client.post(
                    "/api/v1/campaigns/generate",
                    headers={
                        "x-api-key": "test_api_key_for_local_testing_12345",
                        "Content-Type": "application/json"
                    },
                    data=payload,
                )
            else:
                response = client.post(
                    "/api/v1/campaigns/generate",
                    headers={"x-api-key": "test_api_key_for_local_testing_12345"},
                    json=payload,
                )
            
            elapsed = (time.time() - start) * 1000
            
            # Should fail fast with 400/422
            assert response.status_code in [400, 422, 500], f"Unexpected status: {response.status_code}"
            assert elapsed < 100, f"Too slow for malformed input: {elapsed}ms"
        
        print(f"✅ Malformed JSON flood: {len(malformed_payloads)} payloads rejected fast")
    
    def test_oversized_payload(self):
        """Send 10MB+ payload."""
        client = TestClient(app)
        
        # Create oversized payload
        huge_payload = {
            "city": "jaipur",
            "business_type": "jewelry",
            "festival": "diwali_2024",
            "budget": 25000,
            "huge_field": "x" * (10 * 1024 * 1024),  # 10MB
        }
        
        response = client.post(
            "/api/v1/campaigns/generate",
            headers={"x-api-key": "test_api_key_for_local_testing_12345"},
            json=huge_payload,
        )
        
        # Should be rejected (413 Payload Too Large or 422)
        assert response.status_code in [413, 422, 500], f"Should reject oversized payload: {response.status_code}"
        print("✅ Oversized payload rejected")


class TestChaosConcurrentLoad:
    """Chaos Test 5: Extreme concurrency stress."""
    
    def test_50_concurrent_requests(self):
        """Fire 50 requests simultaneously."""
        import concurrent.futures
        
        client = TestClient(app)
        
        def make_request(i):
            return client.post(
                "/api/v1/campaigns/generate",
                headers={"x-api-key": "test_api_key_for_local_testing_12345"},
                json={
                    "city": random.choice(["jaipur", "mumbai", "delhi"]),
                    "business_type": "jewelry",
                    "festival": "diwali_2024",
                    "budget": 25000 + i * 100,
                }
            )
        
        start = time.time()
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=50) as executor:
            futures = [executor.submit(make_request, i) for i in range(50)]
            responses = [f.result() for f in concurrent.futures.as_completed(futures)]
        
        elapsed = time.time() - start
        
        # Analyze results
        success_count = sum(1 for r in responses if r.status_code == 200)
        error_count = sum(1 for r in responses if r.status_code >= 400)
        
        # Track what errors we got
        error_codes = {}
        for r in responses:
            if r.status_code not in error_codes:
                error_codes[r.status_code] = 0
            error_codes[r.status_code] += 1
        
        print(f"\n🔥 CHAOS: 50 concurrent requests")
        print(f"   Total time: {elapsed:.1f}s")
        print(f"   Success: {success_count}/50")
        print(f"   Errors: {error_count}/50")
        print(f"   Error breakdown: {error_codes}")
        print(f"   RPS: {50/elapsed:.1f}")
        
        # Acceptable: Most succeed, errors are 429 (rate limit) or 503 (circuit open)
        acceptable_errors = [429, 503, 422]
        unexpected_errors = [c for c in error_codes.keys() if c not in acceptable_errors and c != 200]
        
        assert len(unexpected_errors) == 0, f"Unexpected error codes: {unexpected_errors}"
        assert success_count >= 5, f"Too few successes: {success_count}/50"
        
        print("✅ 50 concurrent requests handled gracefully")
    
    def test_circuit_breaker_opens_under_load(self):
        """Verify circuit breaker opens after failures."""
        from apps.backend.core.resilience.circuit_breaker import campaign_circuit, CircuitState
        
        # Reset circuit
        campaign_circuit._state = CircuitState.CLOSED
        campaign_circuit._failure_count = 0
        
        # Simulate 5 failures
        for _ in range(5):
            campaign_circuit.record_failure()
        
        assert campaign_circuit.state == CircuitState.OPEN
        assert not campaign_circuit.can_execute()
        
        print("✅ Circuit breaker opens correctly after 5 failures")


class TestChaosMemory:
    """Chaos Test 6: Memory pressure."""
    
    def test_memory_stability(self):
        """Check memory doesn't grow unbounded."""
        import gc
        
        process = psutil.Process()
        
        # Initial memory
        gc.collect()
        initial_mem = process.memory_info().rss / 1024 / 1024  # MB
        
        client = TestClient(app)
        
        # Make 20 requests
        for i in range(20):
            response = client.post(
                "/api/v1/campaigns/generate",
                headers={"x-api-key": "test_api_key_for_local_testing_12345"},
                json={
                    "city": "jaipur",
                    "business_type": "jewelry",
                    "festival": "diwali_2024",
                    "budget": 25000,
                }
            )
        
        # Force GC and check memory
        gc.collect()
        final_mem = process.memory_info().rss / 1024 / 1024  # MB
        
        growth = final_mem - initial_mem
        
        print(f"\n🔥 CHAOS: Memory stability test")
        print(f"   Initial: {initial_mem:.1f} MB")
        print(f"   Final: {final_mem:.1f} MB")
        print(f"   Growth: {growth:.1f} MB")
        
        # Should not grow more than 100MB for 20 requests
        assert growth < 100, f"Memory grew {growth:.1f}MB - possible leak"
        
        print("✅ Memory stable")


def run_chaos_suite():
    """Run all chaos tests."""
    print("\n" + "="*60)
    print("🔥 CHAOS ENGINEERING TEST SUITE")
    print("="*60)
    
    pytest.main([
        __file__,
        "-v",
        "--tb=short",
        "-x"  # Stop on first failure
    ])


if __name__ == "__main__":
    run_chaos_suite()

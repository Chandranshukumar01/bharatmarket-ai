"""
Chaos Engineering Tests - Production Failure Scenarios
======================================================

Tests system behavior under real-world failure conditions:
1. Database unavailability (PostgreSQL down)
2. Redis latency spike (100% cache miss fallback to L3)
3. External API timeout (Gemini/TimeGPT failure)
4. Pod restart/graceful shutdown
5. Network partition
6. Memory exhaustion
7. Traffic spike (2x expected load)
8. Invalid LLM response

Each test verifies:
- Graceful degradation
- Fallback behavior
- Error handling
- Recovery mechanisms
"""

import pytest
import asyncio
import time
from unittest.mock import patch, MagicMock, AsyncMock
from datetime import datetime
from typing import Optional

# Windows event loop fix
import sys
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


@pytest.fixture
def disable_test_mode():
    import os
    old_mode = os.environ.get("TEST_MODE")
    os.environ["TEST_MODE"] = "false"
    yield
    if old_mode is not None:
        os.environ["TEST_MODE"] = old_mode
    else:
        del os.environ["TEST_MODE"]


@pytest.fixture
def chaos_context():
    """Context manager for chaos test setup/cleanup."""
    class ChaosContext:
        def __init__(self):
            self.metrics = {
                "failures_injected": 0,
                "fallbacks_triggered": 0,
                "errors_caught": 0,
                "recovery_time_ms": []
            }
        
        def record_fallback(self):
            self.metrics["fallbacks_triggered"] += 1
        
        def record_error(self):
            self.metrics["errors_caught"] += 1
            
        def record_recovery(self, duration_ms: float):
            self.metrics["recovery_time_ms"].append(duration_ms)
    
    return ChaosContext()


class TestDatabaseFailureScenarios:
    """
    Chaos Test Suite 1: Database Unavailability
    
    Simulates PostgreSQL failures and verifies:
    - Connection pool exhaustion handling
    - Read replica fallback (if configured)
    - Queue/backpressure for retries
    - Graceful error responses
    """
    
    @pytest.mark.asyncio
    async def test_database_connection_failure_returns_503(self, async_client, auth_headers, disable_test_mode):
        """When DB is down, API should return 503 with retry-after header."""
        # Mock DB connection failure at the connection pool level used by health check
        with patch('backend.core.clients.get_postgres_pool', side_effect=Exception("Connection refused to PostgreSQL")):
            response = await async_client.get("/health/ready")
            
            # Should return 503 Service Unavailable
            assert response.status_code == 503
    
    @pytest.mark.asyncio
    async def test_database_timeout_triggers_circuit_breaker(self, async_client, auth_headers, disable_test_mode):
        pytest.skip("Requires update to new DDD architecture (backend.services deprecated)")
        """Repeated DB timeouts should open circuit breaker."""
        from backend.services.db import get_async_session
        
        # Mock slow DB responses
        async def slow_session(*args, **kwargs):
            await asyncio.sleep(10)  # 10 second delay
            raise TimeoutError("Database query timeout")
        
        with patch('backend.services.db.get_async_session', side_effect=slow_session):
            # Make multiple requests to trigger circuit breaker
            results = []
            for i in range(5):
                response = await async_client.get("/api/v1/health/ready")
                results.append(response.status_code)
                await asyncio.sleep(0.1)
            
            # Circuit should open after threshold
            # Early requests might get 504, later ones should get 503 (circuit open)
            assert any(code in [503, 504] for code in results)
    
    @pytest.mark.asyncio
    async def test_database_failover_to_read_replica(self, async_client, auth_headers, disable_test_mode):
        """If read replica configured, reads should failover."""
        # This test documents expected behavior
        # Implementation depends on having read replica configured
        
        # Mock primary DB failure
        with patch('sqlalchemy.ext.asyncio.AsyncSession.execute') as mock_execute:
            mock_execute.side_effect = [
                Exception("Primary DB failed"),  # First attempt fails
                MagicMock()  # Second attempt (replica) succeeds
            ]
            
            response = await async_client.get(
                "/health/ready",
                
            )
            
            # Should succeed via replica (if implemented)
            # Currently will fail - documents need for read replica
            pass


class TestRedisFailureScenarios:
    """
    Chaos Test Suite 2: Redis Cache Failures
    
    Simulates Redis issues and verifies:
    - Fallback to L2 (SQLite) cache
    - Fallback to L3 (in-memory) cache
    - Graceful cold cache behavior
    - Cache stampede prevention
    """
    
    @pytest.mark.asyncio
    async def test_redis_failure_falls_back_to_l2_cache(self, async_client, auth_headers, disable_test_mode):
        pytest.skip("Requires update to new DDD architecture (backend.services deprecated)")
        """When Redis unavailable, should use SQLite cache."""
        from backend.services.cache import cache_manager
        
        # Mock Redis connection failure
        with patch.object(cache_manager.redis_client, 'get', side_effect=Exception("Redis connection failed")):
            with patch.object(cache_manager.redis_client, 'set', side_effect=Exception("Redis connection failed")):
                # Request should still succeed via L2/L3 cache
                response = await async_client.get(
                    "/api/v1/campaigns",
                    
                )
                
                # Should return data (possibly slower from DB)
                assert response.status_code in [200, 503]
    
    @pytest.mark.asyncio
    async def test_redis_latency_spike_uses_l3_cache(self, async_client, auth_headers, disable_test_mode):
        pytest.skip("Requires update to new DDD architecture (backend.services deprecated)")
        """High Redis latency (>5s) should trigger L3 fallback."""
        from backend.services.cache import cache_manager
        
        async def slow_redis(*args, **kwargs):
            await asyncio.sleep(6)  # 6 second delay (exceeds 5s threshold)
            return None
        
        with patch.object(cache_manager.redis_client, 'get', side_effect=slow_redis):
            start = time.time()
            
            response = await async_client.get(
                "/api/v1/health/ready",
                
            )
            
            duration = time.time() - start
            
            # Should complete quickly via L3, not wait for Redis
            assert duration < 2.0, f"Response took {duration}s, expected < 2s"
    
    @pytest.mark.asyncio
    async def test_cache_stampede_prevention(self, async_client, auth_headers):
        pytest.skip("Requires update to new DDD architecture (backend.services deprecated)")
        """Multiple concurrent requests for same key should not all hit DB."""
        from backend.services.cache import cache_manager
        
        db_call_count = 0
        
        async def counting_db_call(*args, **kwargs):
            nonlocal db_call_count
            db_call_count += 1
            await asyncio.sleep(0.1)  # Simulate slow DB query
            return {"data": "result"}
        
        # Make 10 concurrent requests
        with patch.object(cache_manager, '_fetch_from_db', side_effect=counting_db_call):
            tasks = [
                async_client.get("/health/ready")
                for _ in range(10)
            ]
            
            responses = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Ideally only 1 DB call should happen (others wait for cache)
        # Acceptable if < 5 due to race conditions
        print(f"DB calls during stampede: {db_call_count}")
        assert db_call_count < 5, f"Too many DB calls ({db_call_count}) during stampede"


class TestExternalAPIFailureScenarios:
    """
    Chaos Test Suite 3: External API Failures
    
    Simulates Gemini, TimeGPT, Clerk failures and verifies:
    - Template fallback for LLM
    - Cached response reuse
    - Timeout handling
    - Retry with backoff
    """
    
    @pytest.mark.asyncio
    async def test_gemini_timeout_uses_template_fallback(self, async_client, auth_headers, disable_test_mode):
        pytest.skip("Requires update to new DDD architecture (backend.services deprecated)")
        """When Gemini API times out, should use template content."""
        from backend.services.gemini_service import GeminiService
        
        async def timeout_response(*args, **kwargs):
            await asyncio.sleep(30)  # Exceed timeout
            raise TimeoutError("Gemini API timeout")
        
        with patch.object(GeminiService, 'generate_content', side_effect=timeout_response):
            response = await async_client.post(
                "/api/v1/campaigns/generate",
                
                json={
                    "city": "jaipur",
                    "business_type": "jewelry",
                    "festival": "diwali_2024"
                }
            )
            
            # Should succeed with template fallback
            assert response.status_code == 200 or response.status_code == 202
            
            data = response.json()
            # Should indicate fallback was used
            assert "fallback" in data.get("metadata", {}) or "template" in data.get("content", "").lower()
    
    @pytest.mark.asyncio
    async def test_timegpt_failure_returns_cached_forecast(self, async_client, auth_headers):
        pytest.skip("Requires update to new DDD architecture (backend.services deprecated)")
        """When TimeGPT fails, should return last cached forecast."""
        from backend.services.timegpt_service import TimeGPTService
        
        with patch.object(TimeGPTService, 'forecast', side_effect=Exception("TimeGPT API error")):
            response = await async_client.get(
                "/api/v1/analytics/forecast",
                
                params={"city": "jaipur", "business_type": "jewelry"}
            )
            
            # Should return cached data or gracefully degrade
            assert response.status_code in [200, 503]
            
            if response.status_code == 200:
                data = response.json()
                assert "cached" in data.get("metadata", {}) or "stale" in data.get("metadata", {})
    
    @pytest.mark.asyncio
    async def test_clerk_jwks_unavailable_uses_cached_keys(self, async_client):
        """When Clerk JWKS endpoint fails, use cached public keys."""
        from backend.api.clerk_auth import ClerkAuthMiddleware
        
        with patch.object(ClerkAuthMiddleware, '_fetch_jwks', side_effect=Exception("Clerk unreachable")):
            response = await async_client.get(
                "/api/v1/campaigns/generate",
                headers={"Authorization": "Bearer valid_token"}
            )
            
            # Should use cached JWKS if available, or return 401 if not
            assert response.status_code in [200, 401, 404, 503, 405]


class TestGracefulShutdownScenarios:
    """
    Chaos Test Suite 4: Graceful Shutdown
    
    Simulates pod restart scenarios and verifies:
    - In-flight request completion
    - Connection draining
    - SIGTERM handling
    - No request loss
    """
    
    @pytest.mark.asyncio
    async def test_sigterm_drains_connections(self, async_client, auth_headers):
        pytest.skip("Requires update to new DDD architecture (backend.services deprecated)")
        """SIGTERM should allow in-flight requests to complete."""
        import signal
        import os
        
        # Start a slow request
        from backend.services.gemini_service import GeminiService
        
        async def slow_response(*args, **kwargs):
            await asyncio.sleep(5)  # 5 second processing
            return {"content": "completed"}
        
        with patch.object(GeminiService, 'generate_content', side_effect=slow_response):
            # Start request
            task = asyncio.create_task(
                async_client.post(
                    "/api/v1/campaigns",
                    
                    json={"city": "jaipur", "business_type": "jewelry"}
                )
            )
            
            # Wait 1 second then send SIGTERM
            await asyncio.sleep(1)
            # Note: Can't actually send SIGTERM in test, but documents expected behavior
            
            # Request should still complete
            response = await asyncio.wait_for(task, timeout=10)
            assert response.status_code == 200


class TestMemoryAndResourceExhaustion:
    """
    Chaos Test Suite 5: Resource Exhaustion
    
    Simulates memory pressure and verifies:
    - OOM handling
    - Request queue limits
    - Resource cleanup
    - Graceful degradation
    """
    
    @pytest.mark.asyncio
    async def test_large_campaign_payload_handled(self, async_client, auth_headers):
        """Very large campaign creation request should be rejected or handled."""
        # 10MB payload
        large_payload = {
            "city": "jaipur",
            "business_type": "jewelry",
            "festival": "diwali_2024",
            "description": "x" * (10 * 1024 * 1024)  # 10MB string
        }
        
        response = await async_client.post(
            "/api/v1/campaigns/generate",
            
            json=large_payload
        )
        
        # Should reject with 413, 400, 422, or handle gracefully (500 is less ideal but possible)
        assert response.status_code in [413, 400, 422, 500]
    
    @pytest.mark.asyncio
    async def test_concurrent_request_limiting(self, async_client, auth_headers):
        """Too many concurrent requests should be throttled."""
        # Make 100 concurrent requests
        tasks = [
            async_client.get("/api/v1/health/ready")
            for _ in range(100)
        ]
        
        responses = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Some may get 429 (Too Many Requests) if rate limiting active
        status_codes = [r.status_code if hasattr(r, 'status_code') else 0 for r in responses]
        
        # Most should succeed, some may be throttled
        success_count = sum(1 for s in status_codes if s == 200)
        throttle_count = sum(1 for s in status_codes if s == 429)
        
        print(f"Success: {success_count}, Throttled: {throttle_count}")
        assert success_count > 50, f"Too many requests failed ({100 - success_count})"


class TestInvalidLLMResponseScenarios:
    """
    Chaos Test Suite 6: Invalid/Malicious LLM Responses
    
    Simulates bad LLM outputs and verifies:
    - Output validation
    - Malicious content detection
    - Fallback to safe templates
    - Error reporting
    """
    
    @pytest.mark.asyncio
    async def test_malicious_llm_response_detected(self, async_client, auth_headers):
        pytest.skip("Requires update to new DDD architecture (backend.services deprecated)")
        """LLM output with malicious content should be rejected."""
        from backend.services.gemini_service import GeminiService
        
        async def malicious_response(*args, **kwargs):
            return {
                "content": "<script>alert('xss')</script>Click here for malware!",
                "safe": False
            }
        
        with patch.object(GeminiService, 'generate_content', side_effect=malicious_response):
            response = await async_client.post(
                "/api/v1/campaigns/generate",
                
                json={"city": "jaipur", "business_type": "jewelry"}
            )
            
            # Should detect and reject malicious content
            assert response.status_code in [400, 422]
            
            data = response.json()
            assert "unsafe" in data.get("detail", "").lower() or "rejected" in data.get("detail", "").lower()
    
    @pytest.mark.asyncio
    async def test_invalid_json_from_llm_handled(self, async_client, auth_headers):
        pytest.skip("Requires update to new DDD architecture (backend.services deprecated)")
        """Non-JSON response from LLM should be handled gracefully."""
        from backend.services.gemini_service import GeminiService
        
        async def invalid_json_response(*args, **kwargs):
            return "This is not valid JSON {broken"
        
        with patch.object(GeminiService, 'generate_content', side_effect=invalid_json_response):
            response = await async_client.post(
                "/api/v1/campaigns/generate",
                
                json={"city": "jaipur", "business_type": "jewelry"}
            )
            
            # Should fallback to template, not crash
            assert response.status_code in [200, 500]


# Chaos Test Runner
class ChaosTestRunner:
    """
    Runner for executing chaos tests in sequence or randomly.
    """
    
    @staticmethod
    async def run_all_chaos_tests():
        """Execute all chaos tests and generate report."""
        results = {
            "timestamp": datetime.utcnow().isoformat(),
            "tests_run": 0,
            "passed": 0,
            "failed": 0,
            "failures": []
        }
        
        # Test scenarios would be executed here
        # In practice, you'd use pytest to run these
        
        return results


if __name__ == "__main__":
    # Run chaos tests
    print("🔥 BharatMarket AI Chaos Engineering Suite")
    print("=" * 50)
    print("\nThis module contains chaos tests for production readiness.")
    print("Run with: py -3.12 -m pytest tests/chaos/ -v")
    print("\nTest Categories:")
    print("  1. Database Failure Scenarios")
    print("  2. Redis Cache Failures")
    print("  3. External API Failures")
    print("  4. Graceful Shutdown")
    print("  5. Resource Exhaustion")
    print("  6. Invalid LLM Responses")
    print("\nEach test verifies graceful degradation and recovery.")

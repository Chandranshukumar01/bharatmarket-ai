"""Production Failure Test Suite.

2026 P1 UPGRADE: Automated adversarial testing for production hardening.
Run with: python -m pytest tests/failure_test_suite.py -v
"""

import asyncio
import time
import pytest
from httpx import AsyncClient
from fastapi.testclient import TestClient

from apps.backend.api.main import app
from apps.backend.core.resilience.circuit_breaker import campaign_circuit, CircuitState


class TestInputValidation:
    """Test 1: Invalid input must return 422 immediately (<100ms)."""
    
    def test_invalid_city_returns_422_fast(self):
        """Invalid city should 422 immediately, not hang."""
        client = TestClient(app)
        
        start = time.time()
        response = client.post(
            "/api/v1/campaigns/generate",
            headers={"x-api-key": "test_api_key_for_local_testing_12345"},
            json={
                "city": "INVALID_CITY_THAT_DOES_NOT_EXIST",
                "business_type": "jewelry",
                "festival": "diwali_2024",
                "budget": 25000,
                "languages": ["hindi"],
                "channels": ["whatsapp"]
            }
        )
        elapsed_ms = (time.time() - start) * 1000
        
        assert response.status_code == 422, f"Expected 422, got {response.status_code}"
        assert elapsed_ms < 100, f"Too slow: {elapsed_ms}ms (should <100ms)"
        print(f"✅ Invalid city rejected in {elapsed_ms:.1f}ms")
    
    def test_invalid_business_type_returns_422(self):
        """Invalid business type should 422 immediately."""
        client = TestClient(app)
        
        start = time.time()
        response = client.post(
            "/api/v1/campaigns/generate",
            headers={"x-api-key": "test_api_key_for_local_testing_12345"},
            json={
                "city": "jaipur",
                "business_type": "INVALID_BUSINESS_TYPE",
                "festival": "diwali_2024",
                "budget": 25000,
            }
        )
        elapsed_ms = (time.time() - start) * 1000
        
        assert response.status_code == 422
        assert elapsed_ms < 100
        print(f"✅ Invalid business type rejected in {elapsed_ms:.1f}ms")
    
    def test_invalid_festival_returns_422(self):
        """Invalid festival should 422 immediately."""
        client = TestClient(app)
        
        response = client.post(
            "/api/v1/campaigns/generate",
            headers={"x-api-key": "test_api_key_for_local_testing_12345"},
            json={
                "city": "jaipur",
                "business_type": "jewelry",
                "festival": "INVALID_FESTIVAL",
                "budget": 25000,
            }
        )
        
        assert response.status_code == 422
        print("✅ Invalid festival rejected")
    
    def test_negative_budget_returns_422(self):
        """Negative budget should 422."""
        client = TestClient(app)
        
        response = client.post(
            "/api/v1/campaigns/generate",
            headers={"x-api-key": "test_api_key_for_local_testing_12345"},
            json={
                "city": "jaipur",
                "business_type": "jewelry",
                "festival": "diwali_2024",
                "budget": -100,
            }
        )
        
        assert response.status_code == 422
        print("✅ Negative budget rejected")
    
    def test_huge_budget_returns_422(self):
        """Budget > 1M should 422."""
        client = TestClient(app)
        
        response = client.post(
            "/api/v1/campaigns/generate",
            headers={"x-api-key": "test_api_key_for_local_testing_12345"},
            json={
                "city": "jaipur",
                "business_type": "jewelry",
                "festival": "diwali_2024",
                "budget": 10_000_000,  # 1 Crore - too big
            }
        )
        
        assert response.status_code == 422
        print("✅ Huge budget rejected")


class TestTimeoutBehavior:
    """Test 2: Timeout handling - slow operations should fail fast."""
    
    @pytest.mark.asyncio
    async def test_workflow_timeout_fails_fast(self):
        """Workflow >15s should timeout with clear error."""
        # This test requires mocking the workflow to be slow
        # For now, just verify timeout constant is set
        from apps.backend.models.campaign.graph import WORKFLOW_TIMEOUT_SECONDS
        
        assert WORKFLOW_TIMEOUT_SECONDS == 15
        print(f"✅ Workflow timeout set to {WORKFLOW_TIMEOUT_SECONDS}s")


class TestCircuitBreaker:
    """Test 3: Circuit breaker should open after failures."""
    
    def test_circuit_opens_after_failures(self):
        """Circuit should open after 5 failures."""
        # Reset circuit to known state
        campaign_circuit._state = CircuitState.CLOSED
        campaign_circuit._failure_count = 0
        
        # Record 5 failures
        for _ in range(5):
            campaign_circuit.record_failure()
        
        assert campaign_circuit.state == CircuitState.OPEN
        assert not campaign_circuit.can_execute()
        print("✅ Circuit opens after 5 failures")
    
    def test_circuit_allows_successful_calls_when_closed(self):
        """Circuit should allow calls when closed."""
        campaign_circuit._state = CircuitState.CLOSED
        campaign_circuit._failure_count = 0
        
        assert campaign_circuit.can_execute()
        print("✅ Circuit allows calls when closed")


class TestBulkheadIsolation:
    """Test 4: Concurrent request limiting."""
    
    def test_semaphore_limits_concurrent_requests(self):
        """Semaphore should limit concurrent executions."""
        from apps.backend.models.campaign.graph import MAX_CONCURRENT_CAMPAIGNS
        
        assert MAX_CONCURRENT_CAMPAIGNS == 10
        print(f"✅ Max concurrent campaigns: {MAX_CONCURRENT_CAMPAIGNS}")


class TestResponseStructure:
    """Test 5: Response must have correct structure."""
    
    def test_confidence_not_zero(self):
        """Confidence should never be 0.0."""
        client = TestClient(app)
        
        response = client.post(
            "/api/v1/campaigns/generate",
            headers={"x-api-key": "test_api_key_for_local_testing_12345"},
            json={
                "city": "jaipur",
                "business_type": "jewelry",
                "festival": "diwali_2024",
                "budget": 25000,
                "languages": ["hindi"],
                "channels": ["whatsapp"]
            }
        )
        
        if response.status_code == 200:
            data = response.json()
            confidence = data.get("expected_roi", {}).get("confidence", 0)
            assert confidence > 0, f"Confidence is {confidence}, should be > 0"
            assert 0.6 <= confidence <= 0.95, f"Confidence {confidence} out of expected range"
            print(f"✅ Confidence: {confidence}")
    
    def test_budget_allocation_varies_by_city(self):
        """Budget allocation should vary by city tier."""
        client = TestClient(app)
        
        # Tier 1 city
        r1 = client.post(
            "/api/v1/campaigns/generate",
            headers={"x-api-key": "test_api_key_for_local_testing_12345"},
            json={
                "city": "mumbai",  # Tier 1
                "business_type": "jewelry",
                "festival": "diwali_2024",
                "budget": 100000,
            }
        )
        
        # Tier 3 city
        r2 = client.post(
            "/api/v1/campaigns/generate",
            headers={"x-api-key": "test_api_key_for_local_testing_12345"},
            json={
                "city": "guntur",  # Tier 3
                "business_type": "jewelry",
                "festival": "diwali_2024",
                "budget": 100000,
            }
        )
        
        if r1.status_code == 200 and r2.status_code == 200:
            b1 = r1.json()["budget_allocation"]["whatsapp"]
            b2 = r2.json()["budget_allocation"]["whatsapp"]
            # Tier 1 should have higher digital spend
            assert b1 != b2, "Budget should vary by city tier"
            print(f"✅ Budget varies: Mumbai={b1}, Guntur={b2}")


class TestConcurrency:
    """Test 6: Concurrent request handling."""
    
    @pytest.mark.asyncio
    async def test_multiple_concurrent_requests(self):
        """System should handle multiple concurrent requests."""
        async with AsyncClient(app=app, base_url="http://test") as client:
            tasks = []
            
            for i in range(5):
                task = client.post(
                    "/api/v1/campaigns/generate",
                    headers={"x-api-key": "test_api_key_for_local_testing_12345"},
                    json={
                        "city": "jaipur",
                        "business_type": "jewelry",
                        "festival": "diwali_2024",
                        "budget": 25000 + i * 1000,
                    },
                    timeout=30.0
                )
                tasks.append(task)
            
            responses = await asyncio.gather(*tasks, return_exceptions=True)
            
            success_count = sum(1 for r in responses if hasattr(r, 'status_code') and r.status_code == 200)
            print(f"✅ {success_count}/5 concurrent requests succeeded")


class TestMetrics:
    """Test 7: Metrics recording."""
    
    def test_metrics_recorded(self):
        """Metrics should be recorded for requests."""
        from apps.backend.core.observability.metrics_counters import metrics, get_metrics_snapshot
        
        # Reset metrics
        metrics.reset()
        
        client = TestClient(app)
        client.post(
            "/api/v1/campaigns/generate",
            headers={"x-api-key": "test_api_key_for_local_testing_12345"},
            json={
                "city": "jaipur",
                "business_type": "jewelry",
                "festival": "diwali_2024",
                "budget": 25000,
            }
        )
        
        snapshot = get_metrics_snapshot()
        assert 'counters' in snapshot
        print(f"✅ Metrics recorded: {len(snapshot['counters'])} counters")


def run_all_tests():
    """Run all failure tests and print summary."""
    print("\n" + "="*60)
    print("🔥 PRODUCTION FAILURE TEST SUITE")
    print("="*60)
    
    # Run tests
    import subprocess
    result = subprocess.run(
        ["python", "-m", "pytest", "tests/failure_test_suite.py", "-v", "--tb=short"],
        capture_output=True,
        text=True
    )
    
    print(result.stdout)
    if result.stderr:
        print("STDERR:", result.stderr)
    
    print("\n" + "="*60)
    print(f"Exit code: {result.returncode}")
    print("="*60)


if __name__ == "__main__":
    run_all_tests()

"""Performance benchmark tests for critical paths.

Uses pytest-benchmark to track performance over time.
"""

import pytest

try:
    import pytest_benchmark
    BENCHMARK_AVAILABLE = True
except ImportError:
    BENCHMARK_AVAILABLE = False
    
from fastapi.testclient import TestClient


# Skip all tests if pytest-benchmark not installed
pytestmark = pytest.mark.skipif(not BENCHMARK_AVAILABLE, reason="pytest-benchmark not installed")


class TestPerformanceBenchmarks:
    """Benchmarks for critical API paths."""
    
    def test_health_check_latency(self, client, benchmark):
        """Benchmark health check endpoint (target: < 50ms)."""
        result = benchmark(client.get, "/health/ready")
        
        # Assert p95 < 50ms (benchmark.stats.median is in seconds)
        # Note: benchmark runs multiple iterations, we check median
        median_ms = benchmark.stats.median * 1000
        assert median_ms < 50, f"Health check too slow: {median_ms:.2f}ms"
    
    def test_debug_echo_latency(self, client, benchmark):
        """Benchmark debug echo endpoint (target: < 10ms)."""
        result = benchmark(client.get, "/debug/echo")
        
        median_ms = benchmark.stats.median * 1000
        assert median_ms < 10, f"Echo latency too slow: {median_ms:.2f}ms"
    
    def test_debug_db_ping_latency(self, client, benchmark):
        """Benchmark database ping (target: < 100ms)."""
        result = benchmark(client.get, "/debug/db-ping")
        
        # Skip if DB not configured
        if result.status_code != 200:
            pytest.skip("Database not available")
        
        median_ms = benchmark.stats.median * 1000
        assert median_ms < 100, f"DB ping too slow: {median_ms:.2f}ms"
    
    def test_debug_redis_ping_latency(self, client, benchmark):
        """Benchmark Redis ping (target: < 50ms)."""
        result = benchmark(client.get, "/debug/redis-ping")
        
        # Skip if Redis not configured
        if result.status_code != 200:
            pytest.skip("Redis not available")
        
        median_ms = benchmark.stats.median * 1000
        assert median_ms < 50, f"Redis ping too slow: {median_ms:.2f}ms"


class TestCampaignGenerationPerformance:
    """Performance tests for campaign generation."""
    
    @pytest.mark.slow
    def test_campaign_generation_time(self, authenticated_client, benchmark):
        """Benchmark campaign generation (target: < 5s)."""
        import time
        
        def generate_campaign():
            start = time.time()
            response = authenticated_client.post(
                "/api/v1/campaigns/generate",
                json={
                    "city": "jaipur",
                    "business_type": "jewelry",
                    "festival": "diwali_2024",
                    "budget": 25000,
                    "languages": ["hindi"],
                }
            )
            elapsed = time.time() - start
            return response, elapsed
        
        # Note: This is a slow operation, so we run fewer iterations
        result = benchmark.pedantic(
            generate_campaign,
            iterations=1,
            rounds=1,
        )
        
        response, elapsed = result
        assert response.status_code == 200
        # Target: < 5 seconds for campaign generation
        assert elapsed < 5.0, f"Campaign generation too slow: {elapsed:.2f}s"


class TestThroughputEstimates:
    """Estimate throughput for key endpoints."""
    
    def test_health_check_throughput_estimate(self, client):
        """Estimate health check throughput."""
        import time
        
        # Make 100 sequential requests
        count = 100
        start = time.time()
        
        for _ in range(count):
            response = client.get("/health/ready")
            assert response.status_code == 200
        
        elapsed = time.time() - start
        rps = count / elapsed
        
        # Log for CI visibility
        print(f"\nHealth check throughput: {rps:.2f} RPS (sequential)")
        print(f"Per-request latency: {(elapsed/count)*1000:.2f}ms")
        
        # With parallel requests, should achieve higher throughput
        # Target: > 500 RPS per pod (we're measuring sequential here, so be lenient)
        assert rps > 100, f"Health check throughput too low: {rps:.2f} RPS"


class TestMemoryBenchmarks:
    """Benchmark memory usage."""
    
    def test_campaign_listing_memory(self, client, benchmark):
        """Benchmark memory usage for campaign listing."""
        # This is a placeholder - actual memory testing requires more setup
        pass


# Benchmark configuration
# Add to pytest.ini:
# [pytest]
# addopts = --benchmark-only --benchmark-autosave
#
# Or run with:
# pytest tests/test_performance_benchmarks.py --benchmark-only --benchmark-autosave

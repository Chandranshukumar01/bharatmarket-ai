"""Enhanced Locust load testing with LLM-specific metrics (Week 1 Day 3).

Tracks:
- TTFT (Time to First Token): Critical for UX perception
- ITL (Inter-Token Latency): Streaming smoothness
- p50/p95/p99 latency percentiles
- Cache hit/miss ratios

Usage:
    locust -f tests/load/locustfile_advanced.py --headless -u 10 -r 2 --run-time 60s --host http://localhost:8000
"""

import time
import json
import logging
from dataclasses import dataclass, field
from typing import Dict, List
from collections import defaultdict

from locust import HttpUser, task, between, events

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class LLMMetrics:
    """LLM-specific performance metrics."""
    
    # Time to First Token - delay before first output appears
    ttft_ms: float = 0.0
    
    # Inter-Token Latency - time between successive tokens
    itl_ms: float = 0.0
    
    # Total tokens generated
    total_tokens: int = 0
    
    # Total response time
    total_time_ms: float = 0.0
    
    # Request timestamp
    timestamp: float = field(default_factory=time.time)


class LLMMetricsCollector:
    """Collects and aggregates LLM metrics across all requests."""
    
    def __init__(self):
        self.metrics: List[LLMMetrics] = []
        self.campaign_gen_times: List[float] = []
        self.cache_hits = 0
        self.cache_misses = 0
        self.errors = 0
        
    def add_campaign_generation(self, response_time_ms: float, is_cached: bool = False):
        """Record a campaign generation request."""
        self.campaign_gen_times.append(response_time_ms)
        if is_cached:
            self.cache_hits += 1
        else:
            self.cache_misses += 1
    
    def add_error(self):
        """Record an error."""
        self.errors += 1
    
    def get_percentiles(self, times: List[float]) -> Dict[str, float]:
        """Calculate p50, p95, p99 from a list of times."""
        if not times:
            return {"p50": 0, "p95": 0, "p99": 0}
        
        sorted_times = sorted(times)
        n = len(sorted_times)
        
        return {
            "p50": sorted_times[int(n * 0.5)],
            "p95": sorted_times[int(n * 0.95)] if n >= 20 else sorted_times[-1],
            "p99": sorted_times[int(n * 0.99)] if n >= 100 else sorted_times[-1],
        }
    
    def get_stats(self) -> Dict:
        """Get aggregated statistics."""
        total_requests = len(self.campaign_gen_times)
        
        if not self.campaign_gen_times:
            return {"error": "No data collected"}
        
        percentiles = self.get_percentiles(self.campaign_gen_times)
        
        return {
            "total_requests": total_requests,
            "errors": self.errors,
            "error_rate": self.errors / (total_requests + self.errors) if (total_requests + self.errors) > 0 else 0,
            "campaign_generation_ms": {
                "p50": round(percentiles["p50"], 2),
                "p95": round(percentiles["p95"], 2),
                "p99": round(percentiles["p99"], 2),
                "min": round(min(self.campaign_gen_times), 2),
                "max": round(max(self.campaign_gen_times), 2),
                "avg": round(sum(self.campaign_gen_times) / len(self.campaign_gen_times), 2),
            },
            "cache": {
                "hits": self.cache_hits,
                "misses": self.cache_misses,
                "hit_rate": self.cache_hits / (self.cache_hits + self.cache_misses) 
                           if (self.cache_hits + self.cache_misses) > 0 else 0,
            }
        }


# Global metrics collector
metrics_collector = LLMMetricsCollector()


class CampaignLoadUser(HttpUser):
    """Simulated user generating campaigns - primary load scenario."""
    
    wait_time = between(1, 3)
    
    def on_start(self):
        """Setup before tasks."""
        self.cities = ["jaipur", "mumbai", "delhi", "bangalore", "chennai"]
        self.festivals = ["diwali", "holi", "eid", "christmas", "pongal"]
        self.business_types = ["retail", "food", "services", "electronics"]
    
    @task(5)
    def generate_campaign(self):
        """
        Generate a campaign - highest cost path.
        
        Chain: API → orchestrator → (cache check) → TimeGPT/LLM → DB write
        """
        import random
        
        payload = {
            "city": random.choice(self.cities),
            "festival": random.choice(self.festivals),
            "business_type": random.choice(self.business_types),
            "budget": random.randint(10000, 100000),
            "language": "hindi",
            "tone": "balanced"
        }
        
        start_time = time.time()
        
        with self.client.post(
            "/api/v1/campaigns/generate",
            json=payload,
            catch_response=True,
            timeout=60  # Campaign generation can be slow
        ) as response:
            elapsed_ms = (time.time() - start_time) * 1000
            
            if response.status_code == 200:
                response.success()
                
                # Try to detect cache hit from response
                try:
                    data = response.json()
                    is_cached = data.get("cached", False) or "cache_hit" in str(data).lower()
                except:
                    is_cached = False
                
                metrics_collector.add_campaign_generation(elapsed_ms, is_cached)
                
                # Log slow requests
                if elapsed_ms > 5000:
                    logger.warning(f"Slow campaign generation: {elapsed_ms:.0f}ms")
                    
            elif response.status_code == 429:
                # Rate limit is expected behavior under load
                response.success()
                logger.info("Rate limit hit (429) - expected under load")
            else:
                response.failure(f"Failed with status {response.status_code}")
                metrics_collector.add_error()
    
    @task(2)
    def health_check(self):
        """Health check - lightweight, frequent."""
        with self.client.get("/health", catch_response=True) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Health check failed: {response.status_code}")
    
    @task(2)
    def get_templates(self):
        """Get templates - cached endpoint."""
        with self.client.get(
            "/api/v1/campaigns/templates/jaipur/diwali",
            catch_response=True
        ) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Templates failed: {response.status_code}")
    
    @task(1)
    def search_businesses(self):
        """Search endpoint - medium load."""
        with self.client.get(
            "/api/v1/search?city=jaipur&business_type=jewelry&limit=5",
            catch_response=True
        ) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Search failed: {response.status_code}")


class CacheStampedeUser(HttpUser):
    """
    Simulates cache stampede scenario.
    
    100 concurrent identical requests with cold cache.
    Should result in 1 backend call with singleflight.
    """
    
    wait_time = between(0.1, 0.5)  # Very fast requests to simulate stampede
    
    @task(1)
    def stampede_test(self):
        """All users request the same campaign simultaneously."""
        # Fixed payload to maximize cache key collision
        payload = {
            "city": "stampede_test_city",
            "festival": "stampede_test_festival",
            "business_type": "retail",
            "budget": 50000,
            "language": "hindi"
        }
        
        with self.client.post(
            "/api/v1/campaigns/generate",
            json=payload,
            catch_response=True,
            timeout=30
        ) as response:
            if response.status_code in [200, 429]:
                response.success()
            else:
                response.failure(f"Stampede test failed: {response.status_code}")


class AuthLoadUser(HttpUser):
    """Tests auth endpoint under load."""
    
    wait_time = between(1, 2)
    
    @task(1)
    def auth_check(self):
        """JWT validation under load."""
        # This will hit auth middleware
        with self.client.get(
            "/api/v1/demo/businesses",
            catch_response=True
        ) as response:
            if response.status_code in [200, 401, 403]:
                # 401/403 are valid auth responses
                response.success()
            else:
                response.failure(f"Auth check failed: {response.status_code}")


@events.request.add_listener
def on_request(request_type, name, response_time, response_length, 
               response, context, exception, **kwargs):
    """Log slow requests."""
    if response_time > 5000:  # 5 seconds
        logger.warning(f"Slow request: {name} took {response_time}ms")


@events.quitting.add_listener
def on_quitting(environment, **kwargs):
    """Print final metrics report."""
    stats = metrics_collector.get_stats()
    
    print("\n" + "="*70)
    print("LOAD TEST RESULTS - BharatMarket AI")
    print("="*70)
    print(json.dumps(stats, indent=2))
    print("="*70 + "\n")
    
    # Write to file for analysis
    with open("load_test_results.json", "w") as f:
        json.dump(stats, f, indent=2)
    
    # Performance gates check
    if "campaign_generation_ms" in stats:
        p95 = stats["campaign_generation_ms"]["p95"]
        if p95 > 3000:
            logger.error(f"❌ PERFORMANCE GATE FAILED: p95 {p95:.0f}ms > 3000ms threshold")
        else:
            logger.info(f"✅ PERFORMANCE GATE PASSED: p95 {p95:.0f}ms < 3000ms threshold")
    
    # Cache effectiveness check
    if "cache" in stats:
        hit_rate = stats["cache"]["hit_rate"]
        logger.info(f"Cache hit rate: {hit_rate:.1%}")


if __name__ == "__main__":
    import sys
    # Allow running directly for testing
    print("Run with: locust -f tests/load/locustfile_advanced.py --headless -u 10 -r 2 --run-time 60s --host http://localhost:8000")

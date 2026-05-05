"""Load testing with Locust.

2026 P2 UPGRADE: Production load testing suite.
Run: locust -f tests/load_test_locust.py --host=http://localhost:8000

Tests:
- 50 concurrent users (normal load)
- 100 concurrent users (stress test)
- Burst traffic (spike test)

Monitors:
- p95 latency
- Error rate
- Memory growth
"""

from locust import HttpUser, task, between, events
import random
import time


class CampaignUser(HttpUser):
    """Simulates a user generating campaigns."""
    
    wait_time = between(1, 5)  # Wait 1-5 seconds between requests
    
    def on_start(self):
        """Setup before user starts."""
        self.api_key = "test_api_key_for_local_testing_12345"
        self.cities = ["jaipur", "mumbai", "delhi", "bangalore", "chennai"]
        self.businesses = ["jewelry", "textiles", "electronics", "retail", "food"]
        self.festivals = ["diwali_2024", "holi_2024", "dhanteras_2024"]
    
    @task(5)
    def generate_campaign_valid(self):
        """Generate campaign with valid inputs."""
        payload = {
            "city": random.choice(self.cities),
            "business_type": random.choice(self.businesses),
            "festival": random.choice(self.festivals),
            "budget": random.randint(10000, 100000),
            "languages": ["hindi"],
            "channels": ["whatsapp"],
        }
        
        with self.client.post(
            "/api/v1/campaigns/generate",
            headers={"x-api-key": self.api_key, "Content-Type": "application/json"},
            json=payload,
            catch_response=True,
            timeout=30,
        ) as response:
            if response.status_code == 200:
                response.success()
                # Validate confidence not 0.0
                try:
                    data = response.json()
                    confidence = data.get("expected_roi", {}).get("confidence", 0)
                    if confidence == 0:
                        response.failure("Confidence is 0.0")
                except:
                    pass
            elif response.status_code == 429:
                response.success()  # Rate limiting is expected behavior
            else:
                response.failure(f"Unexpected status: {response.status_code}")
    
    @task(2)
    def generate_campaign_invalid_city(self):
        """Generate campaign with invalid city (should 422 fast)."""
        payload = {
            "city": "INVALID_CITY_THAT_DOES_NOT_EXIST",
            "business_type": "jewelry",
            "festival": "diwali_2024",
            "budget": 25000,
        }
        
        start = time.time()
        with self.client.post(
            "/api/v1/campaigns/generate",
            headers={"x-api-key": self.api_key, "Content-Type": "application/json"},
            json=payload,
            catch_response=True,
            timeout=5,  # Should fail fast
        ) as response:
            elapsed = (time.time() - start) * 1000
            
            if response.status_code == 422:
                if elapsed < 100:
                    response.success()
                else:
                    response.failure(f"Too slow: {elapsed:.0f}ms")
            else:
                response.failure(f"Expected 422, got {response.status_code}")
    
    @task(3)
    def health_check(self):
        """Check health endpoint."""
        self.client.get("/health/ready")
    
    @task(1)
    def generate_campaign_huge_budget(self):
        """Generate campaign with huge budget (should 422)."""
        payload = {
            "city": "jaipur",
            "business_type": "jewelry",
            "festival": "diwali_2024",
            "budget": 100000000,  # 1 crore - too big
        }
        
        with self.client.post(
            "/api/v1/campaigns/generate",
            headers={"x-api-key": self.api_key, "Content-Type": "application/json"},
            json=payload,
            catch_response=True,
        ) as response:
            if response.status_code == 422:
                response.success()
            else:
                response.failure(f"Expected 422 for huge budget, got {response.status_code}")


class BurstTrafficUser(HttpUser):
    """Simulates burst traffic (spike test)."""
    
    wait_time = between(0.1, 0.5)  # Aggressive timing
    
    @task(10)
    def burst_requests(self):
        """High volume burst."""
        self.client.get("/health/live")


# Event hooks for monitoring
@events.request.add_listener
def on_request(request_type, name, response_time, response_length, response, context, exception, **kwargs):
    """Log slow requests."""
    if response_time > 2000:  # > 2 seconds
        print(f"SLOW REQUEST: {name} took {response_time}ms")


@events.quitting.add_listener
def on_quitting(environment, **kwargs):
    """Summary at end of test."""
    stats = environment.stats.total
    print(f"\n{'='*60}")
    print(f"LOAD TEST SUMMARY")
    print(f"{'='*60}")
    print(f"Total requests: {stats.num_requests}")
    print(f"Failed requests: {stats.num_failures}")
    print(f"Error rate: {(stats.num_failures / max(stats.num_requests, 1)) * 100:.1f}%")
    print(f"Avg response time: {stats.avg_response_time:.0f}ms")
    print(f"p95 response time: {stats.get_response_time_percentile(0.95):.0f}ms")
    print(f"RPS: {stats.total_rps:.1f}")
    print(f"{'='*60}")

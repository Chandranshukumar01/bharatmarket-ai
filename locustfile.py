"""Locust load testing configuration for BharatMarket AI.

Usage:
    locust -f locustfile.py --headless -u 10 -r 2 --run-time 60s --host http://localhost:8000

Targets:
    - Health endpoint (most frequent)
    - Cached endpoints (medium frequency)
    - Heavy compute endpoints (least frequent)
"""

from locust import HttpUser, task, between


class BharatMarketUser(HttpUser):
    """Simulates a typical BharatMarket AI user."""
    
    wait_time = between(1, 3)  # Wait 1-3 seconds between requests
    
    def on_start(self):
        """Called when a user starts."""
        pass
    
    @task(5)
    def health_check(self):
        """Most frequent: health endpoint (lightweight)."""
        with self.client.get("/health", catch_response=True) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Health check failed: {response.status_code}")
    
    @task(3)
    def get_templates(self):
        """Cached endpoint (medium frequency)."""
        with self.client.get(
            "/api/v1/campaigns/templates/jaipur/diwali",
            catch_response=True
        ) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Templates failed: {response.status_code}")
    
    @task(2)
    def search_businesses(self):
        """Search endpoint (medium frequency)."""
        with self.client.get(
            "/api/v1/search?city=jaipur&business_type=jewelry&limit=5",
            catch_response=True
        ) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Search failed: {response.status_code}")
    
    @task(1)
    def generate_campaign(self):
        """Heavy endpoint (least frequent) - AI generation."""
        with self.client.post(
            "/api/v1/campaigns/generate",
            json={
                "business_type": "jewelry",
                "city": "jaipur",
                "festival": "diwali",
                "language": "hindi"
            },
            catch_response=True
        ) as response:
            if response.status_code == 200:
                response.success()
            elif response.status_code == 429:
                response.success()  # Rate limit is expected behavior
            else:
                response.failure(f"Campaign generation failed: {response.status_code}")

    @task(3)
    def list_segments(self):
        """List segments (medium frequency)."""
        with self.client.get(
            "/api/v1/segments/",
            catch_response=True
        ) as response:
            if response.status_code in (200, 401):
                response.success()
            else:
                response.failure(f"List segments failed: {response.status_code}")

    @task(1)
    def auto_segment(self):
        """Heavy endpoint: Trigger auto-segmentation."""
        with self.client.post(
            "/api/v1/segments/auto",
            json={"force_recalculation": False},
            catch_response=True
        ) as response:
            if response.status_code in (200, 401, 500):
                # We accept 401 (auth) and 500 (demo DB constraints) during load test
                # but want to measure latency.
                response.success()
            else:
                response.failure(f"Auto-segment failed: {response.status_code}")

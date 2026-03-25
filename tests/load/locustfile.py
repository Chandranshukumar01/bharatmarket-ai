"""Load testing configuration for BharatMarket AI."""

from locust import HttpUser, task, between, events
import random
import json
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class CampaignUser(HttpUser):
    """Simulated user generating campaigns."""
    
    wait_time = between(1, 5)
    
    def on_start(self):
        """Login or setup before tasks."""
        self.cities = ["jaipur", "mumbai", "delhi", "bangalore", "chennai"]
        self.festivals = ["diwali", "holi", "eid", "christmas", "pongal"]
        self.business_types = ["retail", "food", "services", "electronics"]
    
    @task(3)
    def generate_campaign(self):
        """Generate a campaign."""
        payload = {
            "city": random.choice(self.cities),
            "festival": random.choice(self.festivals),
            "business_type": random.choice(self.business_types),
            "budget": random.randint(10000, 100000),
            "language": "hindi",
            "tone": "balanced"
        }
        
        with self.client.post(
            "/campaigns/generate",
            json=payload,
            catch_response=True
        ) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Failed with status {response.status_code}")
    
    @task(1)
    def get_campaign_history(self):
        """Get campaign history."""
        self.client.get("/campaigns/history")
    
    @task(2)
    def health_check(self):
        """Check health endpoint."""
        self.client.get("/health/ready")


class ApiUser(HttpUser):
    """API user for health checks and metrics."""
    
    wait_time = between(5, 10)
    
    @task
    def health_check(self):
        """Health check endpoint."""
        self.client.get("/health/ready")
    
    @task
    def metrics(self):
        """Metrics endpoint."""
        self.client.get("/metrics")


@events.request.add_listener
def on_request(request_type, name, response_time, response_length, 
               response, context, exception, **kwargs):
    """Log slow requests."""
    if response_time > 5000:  # 5 seconds
        logger.warning(f"Slow request: {name} took {response_time}ms")


@events.quitting.add_listener
def on_quitting(environment, **kwargs):
    """Summary when quitting."""
    logger.info("Load test completed")
    if environment.stats.total.fail_ratio > 0.1:
        logger.error(f"High failure rate: {environment.stats.total.fail_ratio:.1%}")

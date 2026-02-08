"""
BharatMarket AI - Load Testing Suite using Locust

Run with: locust -f tests/locustfile.py --host=http://localhost:8000

Key scenarios tested:
- Health check endpoint
- Festival sales predictions
- Campaign generation
- Analytics endpoints
"""
from locust import HttpUser, task, between
import random


class BharatMarketUser(HttpUser):
    """Simulates a typical BharatMarket AI user."""
    
    wait_time = between(1, 3)  # Wait 1-3 seconds between tasks
    
    # Test data
    cities = ["jaipur", "lucknow", "surat", "mumbai"]
    festivals = ["diwali_2024", "navratri_2024", "eid_2024", "holi_2024"]
    business_types = ["jewelry", "textiles", "electronics"]
    
    def on_start(self):
        """Called when a user starts. Check health first."""
        self.client.get("/health")
    
    @task(10)
    def health_check(self):
        """Lightweight health check - most common request."""
        self.client.get("/health")
    
    @task(5)
    def predict_festival_sales(self):
        """Simulate prediction request."""
        payload = {
            "city": random.choice(self.cities),
            "business_type": random.choice(self.business_types),
            "festival": random.choice(self.festivals),
            "historical_avg_daily_sales": random.uniform(10000, 100000)
        }
        self.client.post(
            "/api/v1/predictions/festival",
            json=payload,
            name="/api/v1/predictions/festival"
        )
    
    @task(3)
    def get_analytics(self):
        """Fetch analytics dashboard data."""
        self.client.get("/api/v1/analytics/dashboard")
    
    @task(2)
    def get_campaign_history(self):
        """Fetch campaign history."""
        self.client.get("/api/v1/history/campaigns?limit=10")
    
    @task(1)
    def generate_campaign(self):
        """Generate a new campaign (expensive operation)."""
        payload = {
            "city": random.choice(self.cities),
            "festival": random.choice(self.festivals),
            "business_type": random.choice(self.business_types),
            "budget": random.uniform(5000, 50000),
            "language": random.choice(["hindi", "english", "hinglish"])
        }
        self.client.post(
            "/api/v1/campaigns/generate",
            json=payload,
            name="/api/v1/campaigns/generate"
        )


class AdminUser(HttpUser):
    """Simulates an admin checking system metrics."""
    
    wait_time = between(5, 10)  # Admin checks less frequently
    
    @task(5)
    def check_metrics(self):
        """Check Prometheus metrics endpoint."""
        self.client.get("/metrics")
    
    @task(3)
    def check_health(self):
        """Detailed health check."""
        self.client.get("/health")
    
    @task(1)
    def get_model_performance(self):
        """Check AI model performance metrics."""
        self.client.get("/api/v1/analytics/performance")


class StressTestUser(HttpUser):
    """Aggressive user for stress testing."""
    
    wait_time = between(0.1, 0.5)  # Very fast requests
    
    @task
    def rapid_predictions(self):
        """Rapid-fire prediction requests."""
        payload = {
            "city": "jaipur",
            "business_type": "jewelry",
            "festival": "diwali_2024",
            "historical_avg_daily_sales": 50000
        }
        self.client.post(
            "/api/v1/predictions/festival",
            json=payload,
            name="/api/v1/predictions/festival [STRESS]"
        )

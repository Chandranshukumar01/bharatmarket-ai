import random

from locust import FastHttpUser, LoadTestShape, between, task

CITIES = ["mumbai", "hyderabad", "chennai", "kolkata", "jaipur", "pune", "surat", "lucknow"]
BUSINESS_TYPES = ["retail", "grocery", "restaurant", "salon", "electronics", "clothing"]
FESTIVALS = ["diwali", "holi", "eid", "dhanteras", "raksha_bandhan"]


class BharatMarketUser(FastHttpUser):
    # Simulates real user think time (1 to 5 seconds between actions)
    wait_time = between(10, 20)

    @task(6)
    def search_campaigns(self):
        """Simulate a user searching for campaign ideas (60% of traffic)"""
        city = random.choice(CITIES)
        business_type = random.choice(BUSINESS_TYPES)
        self.client.post(
            "/api/v1/search",
            json={
                "query": f"marketing ideas for {business_type} in {city}",
                "filters": {"city": city, "business_type": business_type},
                "hybrid": False,
                "limit": 10,
            },
            name="1. Search Campaigns",
        )

    @task(3)
    def generate_campaign(self):
        """Simulate a user actually generating a full campaign (30% of traffic)"""
        city = random.choice(CITIES)
        business_type = random.choice(BUSINESS_TYPES)
        festival = random.choice(FESTIVALS)
        self.client.post(
            "/api/v1/campaigns/generate",
            json={
                "city": city,
                "business_type": business_type,
                "festival": festival,
                "budget": random.randint(10000, 50000),
                "languages": ["hindi", "english"],
            },
            name="2. Generate Campaign",
        )

    @task(1)
    def view_history(self):
        """Simulate a user viewing their past campaigns (10% of traffic)"""
        self.client.get("/api/v1/history/campaigns", name="3. View History")


class StagedRampShape(LoadTestShape):
    """
    SRE-Grade Staged Ramp Profile
    -----------------------------
    Progression: 100 → 500 → 1k → 2k → 5k → 10k users.
    Duration: 3 minutes (180s) of steady state at each step.
    This helps us pinpoint exactly where the latency curve bends upward.
    """

    stages = [
        {"duration": 60, "users": 100, "spawn_rate": 10},
        {"duration": 120, "users": 500, "spawn_rate": 50},
        {"duration": 180, "users": 1000, "spawn_rate": 100},
        {"duration": 240, "users": 2000, "spawn_rate": 200},
        {"duration": 300, "users": 5000, "spawn_rate": 500},
        {"duration": 360, "users": 10000, "spawn_rate": 1000},
    ]

    def tick(self):
        run_time = self.get_run_time()
        for stage in self.stages:
            if run_time < stage["duration"]:
                tick_data = (stage["users"], stage["spawn_rate"])
                return tick_data
        return None

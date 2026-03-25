#!/usr/bin/env python3
"""
Generate 25+ test campaigns with simulated outcomes for statistical significance.
Run: python scripts/generate_test_data.py

Day 3: Statistical Significance & Portfolio Case Study
"""

import asyncio
import httpx
import secrets
from datetime import datetime

API_URL = "http://localhost:8000/api/v1"

CITIES = ["mumbai", "jaipur", "lucknow", "surat"]
BUSINESS_TYPES = ["jewelry", "textiles", "food"]
FESTIVALS = ["diwali", "holi"]
BUDGETS = [25000, 50000, 75000, 100000, 150000, 200000]

async def generate_campaign(client: httpx.AsyncClient, index: int) -> dict:
    """Generate one campaign with random parameters."""
    
    # Random selection using cryptographically secure random
    city = secrets.choice(CITIES)
    business = secrets.choice(BUSINESS_TYPES)
    festival = secrets.choice(FESTIVALS)
    budget = secrets.choice(BUDGETS)
    
    # Generate campaign
    response = await client.post(
        f"{API_URL}/campaigns/generate",
        json={
            "city": city,
            "business_type": business,
            "festival": festival,
            "budget": budget,
            "language": "hindi",
            "tone": "balanced"
        }
    )
    
    if response.status_code != 200:
        print(f"❌ Campaign {index} failed: {response.status_code}")
        return None
    
    data = response.json()
    campaign_id = data.get("campaign_id") or data.get("id")
    variant_used = data.get("prompt_variant_used", "unknown")
    
    print(f"✅ Campaign {index}: {city} {business} | Variant: {variant_used} | ID: {campaign_id}")
    
    return {
        "id": campaign_id,
        "city": city,
        "business_type": business,
        "festival": festival,
        "budget": budget,
        "variant": variant_used
    }

async def simulate_outcome(client: httpx.AsyncClient, campaign: dict, index: int):
    """Simulate realistic outcome based on variant performance."""
    
    campaign_id = campaign["id"]
    variant = campaign["variant"]
    
    # Simulate different performance by variant (to create spread)
    # Use secrets for seeding to maintain security even in test data
    import random
    rng = random.Random(secrets.randbits(128))  # Securely seeded
    
    base_roas = {
        "basic": rng.uniform(1.0, 1.8),           # Lower performance
        "cultural_deep": rng.uniform(1.8, 3.0),   # Higher performance (winner)
        "competitive_urgency": rng.uniform(1.5, 2.5)  # Medium
    }.get(variant, 1.5)
    
    # Add noise using securely seeded RNG
    roas = base_roas * rng.uniform(0.8, 1.2)
    spend = campaign["budget"] * rng.uniform(0.8, 1.0)  # 80-100% of budget spent
    revenue = spend * roas
    conversions = int(revenue / rng.uniform(2000, 5000))  # ₹2K-5K per conversion
    
    # Impressions/clicks based on spend
    impressions = int(spend / 5)  # ₹5 per impression
    clicks = int(impressions * rng.uniform(0.015, 0.035))  # 1.5-3.5% CTR
    
    outcome = {
        "impressions": impressions,
        "clicks": clicks,
        "conversions": max(conversions, 1),
        "revenue": round(revenue, 2),
        "spend": round(spend, 2),
        "channel": secrets.choice(["whatsapp", "sms", "email"]),
        "city": campaign["city"]
    }
    
    response = await client.post(
        f"{API_URL}/campaigns/analytics/{campaign_id}/outcome",
        json=outcome
    )
    
    if response.status_code == 200:
        print(f"📊 Campaign {index}: ROAS {roas:.2f} | Revenue ₹{revenue:,.0f} | Variant: {variant}")
        return True
    else:
        print(f"❌ Outcome recording failed for {campaign_id}: {response.status_code} - {response.text[:100]}")
        return False

async def main():
    """Generate test data."""
    print("🚀 Generating 25 test campaigns with outcomes...\n")
    print(f"⏰ Started: {datetime.now().strftime('%H:%M:%S')}")
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        # Generate campaigns
        campaigns = []
        for i in range(25):
            campaign = await generate_campaign(client, i+1)
            if campaign:
                campaigns.append(campaign)
            await asyncio.sleep(0.5)  # Rate limiting
        
        print(f"\n✅ Generated {len(campaigns)} campaigns\n")
        
        # Simulate outcomes
        print("📈 Recording outcomes...\n")
        success_count = 0
        for i, campaign in enumerate(campaigns):
            if await simulate_outcome(client, campaign, i+1):
                success_count += 1
            await asyncio.sleep(0.3)
        
        print(f"\n🎉 Test data generation complete!")
        print(f"   Campaigns generated: {len(campaigns)}")
        print(f"   Outcomes recorded: {success_count}")
        print(f"   ⏰ Finished: {datetime.now().strftime('%H:%M:%S')}")
        print(f"\n   Check results:")
        print(f"   curl http://localhost:8000/prompt-analytics/performance")

if __name__ == "__main__":
    asyncio.run(main())

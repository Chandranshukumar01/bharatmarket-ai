#!/usr/bin/env python3
"""
Bypass campaign generation bug. Insert test data directly into database.
"""

import asyncio
import random
import sys
from datetime import datetime, timedelta

# Add project root to path
sys.path.insert(0, r"e:\MBA CSE project\bharatmarket-ai")

from apps.backend.db.session_v2 import get_async_session
from apps.backend.services.db_models import CampaignRun, CampaignOutcome, PromptTestResult

# Test data configuration - using supported cities only
CITIES = ["mumbai", "jaipur", "lucknow", "surat"]
BUSINESS_TYPES = ["jewelry", "textiles", "food"]
FESTIVALS = ["diwali", "holi"]
VARIANTS = ["basic", "cultural_deep", "competitive_urgency"]


async def create_campaign(session, index: int):
    """Create campaign directly in database."""
    
    city = random.choice(CITIES)
    business = random.choice(BUSINESS_TYPES)
    festival = random.choice(FESTIVALS)
    variant = VARIANTS[index % 3]  # Rotate through variants
    
    campaign = CampaignRun(
        city=city,
        business_type=business,
        festival=festival,
        budget=random.choice([25000, 50000, 75000, 100000]),
        language="hindi",
        message=f"{business.title()} {festival.title()} Campaign {index}",
        cultural_score=random.uniform(0.7, 0.95),
        expected_roi=random.uniform(1.2, 2.5)
    )
    
    session.add(campaign)
    await session.commit()
    await session.refresh(campaign)
    
    return campaign, variant


async def create_outcome(session, campaign_id: int, variant: str):
    """Create outcome with ROAS biased by variant performance."""
    
    # Simulate different performance by variant (cultural_deep is winner)
    base_roas = {
        "basic": random.uniform(0.9, 1.5),
        "cultural_deep": random.uniform(1.8, 3.0),  # Winner
        "competitive_urgency": random.uniform(1.4, 2.4)
    }[variant]
    
    spend = random.uniform(20000, 80000)
    revenue = spend * base_roas
    conversions = int(revenue / random.uniform(2000, 5000))
    impressions = int(spend / 5)
    clicks = int(impressions * random.uniform(0.015, 0.035))
    
    outcome = CampaignOutcome(
        campaign_run_id=campaign_id,
        impressions=impressions,
        clicks=clicks,
        conversions=max(conversions, 1),
        revenue=round(revenue, 2),
        spend=round(spend, 2),
        channel=random.choice(["whatsapp", "sms", "email"]),
        city=random.choice(CITIES),
        timestamp=datetime.now() - timedelta(days=random.randint(0, 7))
    )
    
    session.add(outcome)
    await session.commit()
    
    # Also record in PromptTestResult for analytics
    test_result = PromptTestResult(
        variant_name=variant,
        campaign_run_id=campaign_id,
        roas=base_roas,
        conversion_rate=conversions / max(clicks, 1),
        ctr=clicks / max(impressions, 1),
        timestamp=datetime.now(),
        business_type=random.choice(BUSINESS_TYPES),
        city=random.choice(CITIES)
    )
    session.add(test_result)
    await session.commit()
    
    return base_roas


async def main():
    print("🚀 Inserting 25 test campaigns directly to database...\n")
    
    successful = 0
    
    async with get_async_session() as session:
        if session is None:
            print("❌ Database not available")
            return
        
        for i in range(25):
            try:
                # Create campaign
                campaign, variant = await create_campaign(session, i)
                
                # Create outcome
                roas = await create_outcome(session, campaign.id, variant)
                
                print(f"✅ Campaign {i+1}: ID {campaign.id} | {campaign.city} {campaign.business_type} | "
                      f"Variant: {variant} | ROAS: {roas:.2f}")
                
                successful += 1
                
            except Exception as e:
                print(f"❌ Campaign {i+1} failed: {e}")
                continue
    
    print(f"\n🎉 Inserted {successful}/25 campaigns")
    print("\nVerify with:")
    print("  curl http://localhost:8000/prompt-analytics/performance")
    print("\nTrigger optimization:")
    print("  curl -X POST http://localhost:8000/optimize/prompt-optimization/run")


if __name__ == "__main__":
    asyncio.run(main())

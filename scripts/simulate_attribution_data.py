"""
Script to simulate customer journeys and purchases for testing revenue attribution.
"""

import asyncio
import random
import uuid
from datetime import datetime, timedelta

from apps.backend.services.graph_attribution import (
    record_campaign_node,
    record_purchase,
    record_saw_campaign,
)


async def simulate_data(num_customers: int = 5):
    print(f"🚀 Simulating data for {num_customers} customers...")

    campaigns = [
        {"id": "camp_diwali_jewelry", "name": "Diwali Jewelry Special", "business": "jewelry"},
        {"id": "camp_dhanteras_gold", "name": "Dhanteras Gold Rush", "business": "jewelry"},
        {"id": "camp_holi_colors", "name": "Holi Vibrant Collection", "business": "jewelry"},
    ]

    # Ensure campaigns exist
    for camp in campaigns:
        await record_campaign_node(camp["id"], camp)

    products = [
        {"id": "prod_ring_001", "name": "Gold Ring", "price": 15000},
        {"id": "prod_necklace_001", "name": "Diamond Necklace", "price": 50000},
        {"id": "prod_bangles_001", "name": "Silver Bangles", "price": 5000},
    ]

    for i in range(num_customers):
        customer_id = f"cust_{i}_{uuid.uuid4().hex[:6]}"
        print(f"👤 Simulating customer {customer_id}")

        # 1-3 Touchpoints
        num_touches = random.randint(1, 3)
        selected_campaigns = random.sample(campaigns, num_touches)

        base_time = datetime.utcnow() - timedelta(days=30)

        for j, camp in enumerate(selected_campaigns):
            touch_time = base_time + timedelta(days=j * 5)
            # Use specific fields as defined in graph_attribution
            await record_saw_campaign(
                customer_id=customer_id,
                campaign_id=camp["id"],
                engagement_data={
                    "open_rate": random.uniform(0.5, 1.0),
                    "click_rate": random.uniform(0.1, 0.4),
                    "score": random.uniform(0.2, 0.9),
                },
            )
            print(f"  👁️ Saw {camp['name']} at {touch_time.isoformat()}")

        # 1 Purchase
        purchase_id = f"pur_{uuid.uuid4().hex[:8]}"
        product = random.choice(products)
        await record_purchase(
            customer_id=customer_id,
            purchase_id=purchase_id,
            amount=product["price"],
            product_id=product["id"],
            product_data={"name": product["name"]},
        )
        print(f"  💰 Purchased {product['name']} for ₹{product['price']}")

    print("✅ Simulation complete!")


if __name__ == "__main__":
    asyncio.run(simulate_data())

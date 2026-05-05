"""
Data Simulation Script for Revenue Optimization Engine Demo
Populates 1000 customers with diverse behavioral patterns (Champions, At-Risk, etc.)
"""

import asyncio
import logging
import random
import uuid
from datetime import datetime, timedelta

from apps.backend.services.db import get_async_session
from apps.backend.services.db_models import Business, Customer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def simulate_data():
    async with get_async_session() as session:
        if session is None:
            logger.error("❌ Database session unavailable. Ensure DATABASE_URL is set.")
            return

        # 1. Ensure Default Business Exists
        biz_id = uuid.UUID("00000000-0000-0000-0000-000000000001")
        biz = await session.get(Business, biz_id)
        if not biz:
            biz = Business(id=biz_id, name="Bharat Heritage Silks")
            session.add(biz)
            await session.commit()
            logger.info("✅ Created default business: Bharat Heritage Silks")

        # 2. Clear existing customers for clean demo (Optional)
        # For simplicity, we'll just check count
        from sqlalchemy import func, select

        count = (await session.execute(select(func.count()).select_from(Customer))).scalar()
        if count >= 1000:
            logger.info(f"✨ Database already has {count} customers. Skipping generation.")
            return

        # 3. Generate 1000 Diverse Customers
        logger.info("🚀 Generating 1000 customers with diverse behavioral profiles...")

        for i in range(1000):
            customer_id = uuid.uuid4()

            # Profile 1: Champions (Top 10%)
            if i < 100:
                orders = random.randint(15, 30)
                aov = random.uniform(3500, 7000)
                last_days = random.randint(1, 20)
                discount_rate = random.uniform(0.05, 0.15)

            # Profile 2: Loyalists (Next 20%)
            elif i < 300:
                orders = random.randint(6, 12)
                aov = random.uniform(1500, 3000)
                last_days = random.randint(15, 60)
                discount_rate = random.uniform(0.1, 0.25)

            # Profile 3: At Risk (Next 20%) - Used to be good, now silent
            elif i < 500:
                orders = random.randint(4, 10)
                aov = random.uniform(2000, 4500)
                last_days = random.randint(95, 180)  # Long time
                discount_rate = random.uniform(0.2, 0.4)

            # Profile 4: New/Occasional (Rest 50%)
            else:
                orders = random.randint(1, 3)
                aov = random.uniform(500, 1500)
                last_days = random.randint(30, 300)
                discount_rate = random.uniform(0.3, 0.7)  # Highly price sensitive

            last_order_at = datetime.utcnow() - timedelta(days=last_days)

            customer = Customer(
                id=customer_id,
                business_id=biz_id,
                name=f"Demo User {i+1000}",
                email=f"user_{i}@example.in",
                total_orders=orders,
                total_revenue=orders * aov,
                avg_order_value=round(aov, 2),
                last_order_at=last_order_at,
                city_tier=random.choice([1, 2, 2, 3]),
                preferred_language=random.choice(
                    ["hindi", "hindi", "english", "gujarati", "tamil"]
                ),
                discount_usage_rate=round(discount_rate, 2),
            )
            session.add(customer)

            if (i + 1) % 200 == 0:
                await session.commit()
                logger.info(f"  ... {i+1} customers generated")

        await session.commit()
        logger.info("✅ 1000 demo customers successfully populated.")


if __name__ == "__main__":
    asyncio.run(simulate_data())

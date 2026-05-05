"""Shared fixtures for segmentation integration tests.

INTEGRATION DISCIPLINE:
- Real SQLite async database (aiosqlite) - inherited from tests/integration/conftest.py
- Deterministic data fixtures
- One flow per test file
- Marked with @pytest.mark.integration

NOTE: db_session fixture inherited from parent tests/integration/conftest.py
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from uuid import uuid4
from decimal import Decimal


@pytest.fixture
async def segmentation_service(db_session):
    """SegmentationService with real database session."""
    from apps.backend.domain.analytics.segmentation import SegmentationService
    return SegmentationService(db=db_session)


@pytest.fixture
async def test_business_with_customers(db_session):
    """Create test business with 5 customers and 15 orders."""
    from apps.backend.core.db.models import Customer, Order

    business_id = uuid4()
    base_time = datetime.now()

    customers_data = [
        {
            "id": uuid4(),
            "business_id": business_id,
            "email": "champion@test.com",
            "name": "Champion Customer",
            "city_tier": 1,
            "orders": [
                {"amount": Decimal("1200"), "days_ago": 5},
                {"amount": Decimal("1500"), "days_ago": 10},
                {"amount": Decimal("2000"), "days_ago": 15},
                {"amount": Decimal("1800"), "days_ago": 20},
            ],
        },
        {
            "id": uuid4(),
            "business_id": business_id,
            "email": "loyal@test.com",
            "name": "Loyal Customer",
            "city_tier": 1,
            "orders": [
                {"amount": Decimal("800"), "days_ago": 15},
                {"amount": Decimal("600"), "days_ago": 30},
                {"amount": Decimal("700"), "days_ago": 45},
            ],
        },
        {
            "id": uuid4(),
            "business_id": business_id,
            "email": "potential@test.com",
            "name": "Potential Loyalist",
            "city_tier": 2,
            "orders": [
                {"amount": Decimal("500"), "days_ago": 10},
                {"amount": Decimal("450"), "days_ago": 25},
            ],
        },
        {
            "id": uuid4(),
            "business_id": business_id,
            "email": "atrisk@test.com",
            "name": "At Risk Customer",
            "city_tier": 2,
            "orders": [
                {"amount": Decimal("1000"), "days_ago": 75},
                {"amount": Decimal("1200"), "days_ago": 80},
                {"amount": Decimal("800"), "days_ago": 85},
            ],
        },
        {
            "id": uuid4(),
            "business_id": business_id,
            "email": "new@test.com",
            "name": "New Customer",
            "city_tier": 3,
            "orders": [
                {"amount": Decimal("300"), "days_ago": 5},
            ],
        },
    ]

    created_customers = []

    for cust_data in customers_data:
        # Calculate RFM metrics from orders
        orders = cust_data["orders"]
        total_orders = len(orders)
        total_revenue = sum(float(o["amount"]) for o in orders)
        avg_order_value = total_revenue / total_orders if total_orders > 0 else 0

        # Find order dates
        order_dates = [base_time - timedelta(days=o["days_ago"]) for o in orders]
        first_order_at = min(order_dates)
        last_order_at = max(order_dates)

        customer = Customer(
            id=cust_data["id"],
            business_id=cust_data["business_id"],
            email=cust_data["email"],
            name=cust_data["name"],
            city_tier=cust_data.get("city_tier"),
            # Set RFM fields required for segmentation
            total_orders=total_orders,
            total_revenue=total_revenue,
            avg_order_value=avg_order_value,
            first_order_at=first_order_at,
            last_order_at=last_order_at,
        )
        db_session.add(customer)
        await db_session.flush()
        created_customers.append(customer)

        for order_data in cust_data["orders"]:
            order_time = base_time - timedelta(days=order_data["days_ago"])
            order = Order(
                id=uuid4(),
                customer_id=customer.id,
                amount=float(order_data["amount"]),
                created_at=order_time,
            )
            db_session.add(order)

    await db_session.commit()

    return {
        "business_id": business_id,
        "customers": created_customers,
        "customer_count": len(created_customers),
    }

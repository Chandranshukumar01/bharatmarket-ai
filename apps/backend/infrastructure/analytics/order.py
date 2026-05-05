"""Order Management Service for BharatMarket AI.
Tracks customer transactions and triggers RFM updates.
"""

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.db import get_async_session
from backend.core.db.models import Customer, Order
from backend.infrastructure.analytics.segmentation import SegmentationService
from backend.infrastructure.common.background_tasks import task_manager, TaskPriority

logger = logging.getLogger(__name__)


class OrderService:
    """Service for managing customer orders and transactions."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def record_order(
        self,
        business_id: UUID,
        customer_id: UUID,
        amount: float,
        discount_amount: float = 0.0,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[Order]:
        """Record a new customer order and trigger RFM calculation."""
        try:
            # Transactionally lock customer row to avoid concurrent update races.
            async with self.db.begin():
                customer_stmt = (
                    select(Customer)
                    .where(
                        Customer.id == customer_id,
                        Customer.business_id == business_id,
                    )
                    .with_for_update()
                )
                customer_result = await self.db.execute(customer_stmt)
                customer = customer_result.scalar_one_or_none()
                if not customer:
                    logger.warning(
                        "Order record failed: Customer %s not found for business %s",
                        customer_id,
                        business_id,
                    )
                    return None

                # Create order record
                order = Order(
                    customer_id=customer_id,
                    amount=amount,
                    discount_amount=discount_amount,
                    created_at=datetime.now(timezone.utc),
                )
                self.db.add(order)
                await self.db.flush()

            await self.db.refresh(order)

            logger.info(
                f"Order {order.id} recorded for customer {customer_id}: ₹{amount}"
            )

            # Trigger RFM recalculation in background
            def create_rfm_task():
                async def _task():
                    async with get_async_session() as session:
                        service = SegmentationService(session)
                        await service.recalculate_customer_rfm(customer_id)

                return _task()

            await task_manager.submit(
                name=f"rfm_update_{customer_id}",
                coro_factory=create_rfm_task,
                priority=TaskPriority.MEDIUM,
            )

            return order
        except Exception as e:
            logger.error(f"Failed to record order: {e}")
            await self.db.rollback()
            return None

    async def get_customer_orders(
        self, customer_id: UUID, limit: int = 50, offset: int = 0
    ) -> List[Order]:
        """Retrieve order history for a specific customer."""
        query = (
            select(Order)
            .where(Order.customer_id == customer_id)
            .order_by(Order.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.db.execute(query)
        return list(result.scalars().all())


async def get_order_service() -> OrderService:
    """FastAPI dependency for order service."""
    async with get_async_session() as db:
        if db is None:
            raise Exception("Database session unavailable")
        yield OrderService(db)

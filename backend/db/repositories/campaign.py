"""Campaign Repository - Data access layer for campaign entities.

Implements repository pattern for clean data access abstraction.
"""

from __future__ import annotations

from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update, delete, desc
from sqlalchemy.ext.asyncio import AsyncSession

from backend.services.db_models import CampaignRun as Campaign


class CampaignRepository:
    """Repository for Campaign entity data access."""
    
    def __init__(self, session: AsyncSession):
        self._session = session
    
    async def get_by_id(self, campaign_id: UUID) -> Optional[Campaign]:
        """Get campaign by ID."""
        result = await self._session.execute(
            select(Campaign).where(Campaign.id == campaign_id)
        )
        return result.scalar_one_or_none()
    
    async def get_by_user(
        self, 
        user_id: str, 
        limit: int = 50, 
        offset: int = 0
    ) -> List[Campaign]:
        """Get campaigns for a user with pagination."""
        result = await self._session.execute(
            select(Campaign)
            .where(Campaign.user_id == user_id)
            .order_by(desc(Campaign.created_at))
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())
    
    async def create(self, campaign: Campaign) -> Campaign:
        """Create a new campaign."""
        self._session.add(campaign)
        await self._session.flush()
        await self._session.refresh(campaign)
        return campaign
    
    async def update(
        self, 
        campaign_id: UUID, 
        data: Dict[str, Any]
    ) -> Optional[Campaign]:
        """Update campaign by ID."""
        await self._session.execute(
            update(Campaign)
            .where(Campaign.id == campaign_id)
            .values(**data, updated_at=datetime.utcnow())
        )
        return await self.get_by_id(campaign_id)
    
    async def delete(self, campaign_id: UUID) -> bool:
        """Delete campaign by ID."""
        result = await self._session.execute(
            delete(Campaign).where(Campaign.id == campaign_id)
        )
        return result.rowcount > 0
    
    async def count_by_user(self, user_id: str) -> int:
        """Count campaigns for a user."""
        result = await self._session.execute(
            select(Campaign)
            .where(Campaign.user_id == user_id)
        )
        return len(result.scalars().all())
    
    async def get_recent(
        self, 
        user_id: str, 
        days: int = 30, 
        limit: int = 10
    ) -> List[Campaign]:
        """Get recent campaigns for a user."""
        from datetime import timedelta
        
        cutoff = datetime.utcnow() - timedelta(days=days)
        result = await self._session.execute(
            select(Campaign)
            .where(Campaign.user_id == user_id)
            .where(Campaign.created_at >= cutoff)
            .order_by(desc(Campaign.created_at))
            .limit(limit)
        )
        return list(result.scalars().all())
    
    async def get_by_city(
        self, 
        city: str, 
        user_id: Optional[str] = None,
        limit: int = 50
    ) -> List[Campaign]:
        """Get campaigns by city, optionally filtered by user."""
        query = select(Campaign).where(Campaign.city == city)
        
        if user_id:
            query = query.where(Campaign.user_id == user_id)
        
        result = await self._session.execute(
            query.order_by(desc(Campaign.created_at)).limit(limit)
        )
        return list(result.scalars().all())
    
    async def get_by_festival(
        self, 
        festival: str, 
        user_id: Optional[str] = None,
        limit: int = 50
    ) -> List[Campaign]:
        """Get campaigns by festival, optionally filtered by user."""
        query = select(Campaign).where(Campaign.festival == festival)
        
        if user_id:
            query = query.where(Campaign.user_id == user_id)
        
        result = await self._session.execute(
            query.order_by(desc(Campaign.created_at)).limit(limit)
        )
        return list(result.scalars().all())


class CampaignRepositoryFactory:
    """Factory for creating CampaignRepository instances."""
    
    @staticmethod
    def create(session: AsyncSession) -> CampaignRepository:
        return CampaignRepository(session)

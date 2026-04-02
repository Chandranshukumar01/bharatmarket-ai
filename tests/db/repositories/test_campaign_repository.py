"""Unit tests for CampaignRepository.

Covers all CRUD operations and query methods.
"""

import pytest
from uuid import uuid4
from datetime import datetime

from backend.db.repositories.campaign import CampaignRepository
from backend.services.db_models import CampaignRun as Campaign


class TestCampaignRepository:
    """Test suite for CampaignRepository."""
    
    @pytest.fixture
    def repository(self, db_session):
        """Create repository instance."""
        return CampaignRepository(db_session)
    
    @pytest.fixture
    def sample_campaign(self):
        """Create sample campaign data."""
        return Campaign(
            id=uuid4(),
            user_id="test_user_123",
            city="jaipur",
            business_type="jewelry",
            festival="diwali_2024",
            budget=25000,
            languages=["hindi"],
            content={"hindi": "Test campaign content"},
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
    
    async def test_create_campaign(self, repository, sample_campaign):
        """Test creating a new campaign."""
        # Act
        created = await repository.create(sample_campaign)
        
        # Assert
        assert created.id == sample_campaign.id
        assert created.user_id == sample_campaign.user_id
        assert created.city == "jaipur"
        assert created.business_type == "jewelry"
    
    async def test_get_by_id(self, repository, sample_campaign):
        """Test retrieving campaign by ID."""
        # Arrange
        created = await repository.create(sample_campaign)
        
        # Act
        retrieved = await repository.get_by_id(created.id)
        
        # Assert
        assert retrieved is not None
        assert retrieved.id == created.id
        assert retrieved.city == sample_campaign.city
    
    async def test_get_by_id_not_found(self, repository):
        """Test retrieving non-existent campaign."""
        # Act
        result = await repository.get_by_id(uuid4())
        
        # Assert
        assert result is None
    
    async def test_get_by_user(self, repository):
        """Test retrieving campaigns by user ID."""
        # Arrange
        user_id = "user_test_456"
        campaigns = [
            Campaign(
                id=uuid4(),
                user_id=user_id,
                city="jaipur",
                business_type="jewelry",
                festival="diwali_2024",
                budget=25000,
                languages=["hindi"],
                content={},
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            ),
            Campaign(
                id=uuid4(),
                user_id=user_id,
                city="surat",
                business_type="textiles",
                festival="navratri_2024",
                budget=50000,
                languages=["gujarati"],
                content={},
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            ),
        ]
        for campaign in campaigns:
            await repository.create(campaign)
        
        # Act
        results = await repository.get_by_user(user_id)
        
        # Assert
        assert len(results) == 2
        assert all(c.user_id == user_id for c in results)
    
    async def test_get_by_user_pagination(self, repository):
        """Test pagination in get_by_user."""
        # Arrange
        user_id = "user_pagination_789"
        for i in range(10):
            campaign = Campaign(
                id=uuid4(),
                user_id=user_id,
                city="jaipur",
                business_type="jewelry",
                festival="diwali_2024",
                budget=25000,
                languages=["hindi"],
                content={},
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            await repository.create(campaign)
        
        # Act - Get first 5
        page1 = await repository.get_by_user(user_id, limit=5, offset=0)
        # Act - Get next 5
        page2 = await repository.get_by_user(user_id, limit=5, offset=5)
        
        # Assert
        assert len(page1) == 5
        assert len(page2) == 5
    
    async def test_update_campaign(self, repository, sample_campaign):
        """Test updating campaign data."""
        # Arrange
        created = await repository.create(sample_campaign)
        
        # Act
        updated = await repository.update(
            created.id,
            {"city": "mumbai", "budget": 50000}
        )
        
        # Assert
        assert updated is not None
        assert updated.city == "mumbai"
        assert updated.budget == 50000
        # Other fields unchanged
        assert updated.business_type == "jewelry"
    
    async def test_update_not_found(self, repository):
        """Test updating non-existent campaign."""
        # Act
        result = await repository.update(uuid4(), {"city": "mumbai"})
        
        # Assert
        assert result is None
    
    async def test_delete_campaign(self, repository, sample_campaign):
        """Test deleting campaign."""
        # Arrange
        created = await repository.create(sample_campaign)
        
        # Act
        deleted = await repository.delete(created.id)
        
        # Assert
        assert deleted is True
        # Verify it's gone
        result = await repository.get_by_id(created.id)
        assert result is None
    
    async def test_delete_not_found(self, repository):
        """Test deleting non-existent campaign."""
        # Act
        result = await repository.delete(uuid4())
        
        # Assert
        assert result is False
    
    async def test_count_by_user(self, repository):
        """Test counting campaigns for user."""
        # Arrange
        user_id = "user_count_abc"
        for i in range(5):
            campaign = Campaign(
                id=uuid4(),
                user_id=user_id,
                city="jaipur",
                business_type="jewelry",
                festival="diwali_2024",
                budget=25000,
                languages=["hindi"],
                content={},
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            await repository.create(campaign)
        
        # Act
        count = await repository.count_by_user(user_id)
        
        # Assert
        assert count == 5
    
    async def test_get_recent(self, repository):
        """Test getting recent campaigns."""
        # Arrange
        user_id = "user_recent_def"
        # Create campaign
        campaign = Campaign(
            id=uuid4(),
            user_id=user_id,
            city="jaipur",
            business_type="jewelry",
            festival="diwali_2024",
            budget=25000,
            languages=["hindi"],
            content={},
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        await repository.create(campaign)
        
        # Act
        recent = await repository.get_recent(user_id, days=30, limit=10)
        
        # Assert
        assert len(recent) == 1
        assert recent[0].id == campaign.id
    
    async def test_get_by_city(self, repository):
        """Test filtering by city."""
        # Arrange
        user_id = "user_city_ghi"
        cities = ["jaipur", "jaipur", "mumbai"]
        for city in cities:
            campaign = Campaign(
                id=uuid4(),
                user_id=user_id,
                city=city,
                business_type="jewelry",
                festival="diwali_2024",
                budget=25000,
                languages=["hindi"],
                content={},
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            await repository.create(campaign)
        
        # Act
        jaipur_campaigns = await repository.get_by_city("jaipur", user_id=user_id)
        
        # Assert
        assert len(jaipur_campaigns) == 2
        assert all(c.city == "jaipur" for c in jaipur_campaigns)
    
    async def test_get_by_festival(self, repository):
        """Test filtering by festival."""
        # Arrange
        user_id = "user_fest_jkl"
        festivals = ["diwali_2024", "diwali_2024", "holi_2025"]
        for festival in festivals:
            campaign = Campaign(
                id=uuid4(),
                user_id=user_id,
                city="jaipur",
                business_type="jewelry",
                festival=festival,
                budget=25000,
                languages=["hindi"],
                content={},
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            await repository.create(campaign)
        
        # Act
        diwali_campaigns = await repository.get_by_festival("diwali_2024", user_id=user_id)
        
        # Assert
        assert len(diwali_campaigns) == 2
        assert all(c.festival == "diwali_2024" for c in diwali_campaigns)

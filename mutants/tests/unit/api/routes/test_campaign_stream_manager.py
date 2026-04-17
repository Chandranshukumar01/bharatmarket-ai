"""Tests for campaign_stream_manager.py (backend/api/routes/campaign_stream_manager.py).

Campaign stream lifecycle management tests.
"""
import pytest
import asyncio
from unittest.mock import MagicMock, AsyncMock, patch

from backend.api.routes.campaign_stream_manager import (
    CampaignStatus,
    CampaignStreamManager,
)


@pytest.mark.unit
def test_campaign_status_model():
    """Test CampaignStatus Pydantic model."""
    status = CampaignStatus(
        campaign_id="camp_123",
        status="processing",
        progress=50,
        message="Generating content..."
    )
    
    assert status.campaign_id == "camp_123"
    assert status.status == "processing"
    assert status.progress == 50


@pytest.mark.unit
def test_campaign_status_with_result():
    """Test CampaignStatus with result data."""
    status = CampaignStatus(
        campaign_id="camp_456",
        status="completed",
        progress=100,
        result={"title": "Diwali Sale", "content": "50% off!"}
    )
    
    assert status.result["title"] == "Diwali Sale"


@pytest.mark.unit
def test_campaign_stream_manager_init():
    """Test CampaignStreamManager initialization."""
    manager = CampaignStreamManager()
    
    assert manager._queue_maxsize == 100
    assert manager._cleanup_interval == 30.0
    assert manager._started is False


@pytest.mark.unit
def test_campaign_stream_manager_init_custom_params():
    """Test CampaignStreamManager with custom parameters."""
    manager = CampaignStreamManager(
        queue_maxsize=50,
        cleanup_interval=60.0
    )
    
    assert manager._queue_maxsize == 50
    assert manager._cleanup_interval == 60.0


@pytest.mark.unit
@pytest.mark.asyncio
async def test_campaign_stream_manager_startup():
    """Test CampaignStreamManager startup."""
    manager = CampaignStreamManager()
    
    with patch.object(manager, '_cleanup_loop'):
        await manager.startup()
    
    assert manager._started is True
    assert manager._shutdown_event is not None
    
    # Cleanup
    await manager.shutdown()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_campaign_stream_manager_shutdown():
    """Test CampaignStreamManager shutdown."""
    manager = CampaignStreamManager()
    
    with patch.object(manager, '_cleanup_loop'):
        await manager.startup()
    
    await manager.shutdown()
    
    assert manager._started is False


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_queue_creates_new_queue():
    """Test get_queue creates a new queue for new campaign."""
    manager = CampaignStreamManager()
    
    with patch.object(manager, '_cleanup_loop'):
        await manager.startup()
    
    try:
        queue = await manager.get_queue("camp_123")
        
        assert queue is not None
        assert isinstance(queue, asyncio.Queue)
        assert queue.maxsize == 100
    finally:
        await manager.shutdown()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_queue_returns_existing_queue():
    """Test get_queue returns existing queue for known campaign."""
    manager = CampaignStreamManager()
    
    with patch.object(manager, '_cleanup_loop'):
        await manager.startup()
    
    try:
        queue1 = await manager.get_queue("camp_123")
        queue2 = await manager.get_queue("camp_123")
        
        assert queue1 is queue2
    finally:
        await manager.shutdown()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_update_campaign_status():
    """Test update_campaign_status sends status update."""
    manager = CampaignStreamManager()
    
    with patch.object(manager, '_cleanup_loop'):
        await manager.startup()
    
    try:
        await manager.update_campaign_status(
            campaign_id="camp_123",
            status="processing",
            progress=75,
            message="Almost done"
        )
        
        # Verify queue was created and has message
        queue = await manager.get_queue("camp_123")
        assert queue.qsize() == 1
    finally:
        await manager.shutdown()

"""Tests for campaign_stream_unit.py (backend/api/routes/campaign_stream).

Server-Sent Events (SSE) for real-time campaign status updates.
"""
import pytest
import asyncio
from unittest.mock import MagicMock, AsyncMock, patch

from backend.api.routes.campaign_stream import (
    get_campaign_queue,
    update_campaign_status,
    campaign_status_generator,
    stream_campaign_generation,
)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_campaign_queue():
    """Test get_campaign_queue delegates to manager."""
    with patch('backend.api.routes.campaign_stream.campaign_stream_manager') as mock_manager:
        mock_queue = MagicMock()
        mock_manager.get_queue = AsyncMock(return_value=mock_queue)
        
        result = await get_campaign_queue("campaign_123")
        
        mock_manager.get_queue.assert_awaited_once_with("campaign_123")
        assert result == mock_queue


@pytest.mark.unit
@pytest.mark.asyncio
async def test_update_campaign_status():
    """Test update_campaign_status delegates to manager."""
    with patch('backend.api.routes.campaign_stream.campaign_stream_manager') as mock_manager:
        mock_manager.update_campaign_status = AsyncMock()
        
        await update_campaign_status(
            campaign_id="campaign_123",
            status="processing",
            progress=50,
            message="Test message"
        )
        
        mock_manager.update_campaign_status.assert_awaited_once()
        call_kwargs = mock_manager.update_campaign_status.call_args.kwargs
        assert call_kwargs["campaign_id"] == "campaign_123"
        assert call_kwargs["status"] == "processing"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_campaign_status_generator():
    """Test campaign_status_generator delegates to manager."""
    with patch('backend.api.routes.campaign_stream.campaign_stream_manager') as mock_manager:
        # Mock async generator
        async def mock_generator(campaign_id):
            yield "event: status\ndata: {}\n\n"
        
        mock_manager.campaign_status_generator = mock_generator
        
        events = []
        async for event in campaign_status_generator("campaign_123"):
            events.append(event)
        
        assert len(events) == 1


@pytest.mark.unit
@pytest.mark.asyncio
@patch('backend.api.routes.campaign_stream.update_campaign_status')
@patch('backend.api.routes.campaign_stream.asyncio.sleep', return_value=None)
async def test_stream_campaign_generation(mock_sleep, mock_update):
    """Test stream_campaign_generation sends status updates."""
    await stream_campaign_generation(
        campaign_id="campaign_123",
        city="mumbai",
        festival="diwali",
        business_type="retail",
        language="hindi"
    )
    
    # Should call update_campaign_status multiple times
    assert mock_update.call_count >= 5  # Initial + 4 steps + complete

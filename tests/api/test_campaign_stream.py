import asyncio
import gc
import pytest
from unittest.mock import patch, MagicMock
from fastapi import Request
from fastapi.responses import StreamingResponse
from backend.api.routes.campaign_stream import (
    get_campaign_queue,
    update_campaign_status,
    campaign_status_generator,
    stream_campaign_generation,
    campaign_generators,
    CampaignStatus,
    campaign_stream
)

@pytest.fixture(autouse=True)
def cleanup_generators():
    """
    Clear BOTH module-level dicts before and after every test.
    Cancel stale background cleanup task from previous event loop.
    Drain queues to unblock waiting coroutines.
    """
    from backend.api.routes.campaign_stream import (
        _campaign_generators,
        _campaign_last_access,
        _cleanup_task,
    )
    
    # Cancel stale task from a dead event loop before clearing state
    if _cleanup_task is not None and not _cleanup_task.done():
        _cleanup_task.cancel()
    
    # Pre-test: start clean regardless of previous test's state
    _campaign_generators.clear()
    _campaign_last_access.clear()
    
    yield
    
    # Post-test: drain any queues still registered to unblock waiting coroutines
    for campaign_id in list(_campaign_last_access.keys()):
        q = _campaign_generators.get(campaign_id)
        if q is not None:
            while not q.empty():
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    break
    
    _campaign_generators.clear()
    _campaign_last_access.clear()
    gc.collect()  # Break reference cycles that prevent WeakValueDict eviction

def test_get_campaign_queue():
    """Test that a queue is created or retrieved correctly."""
    camp_id = "test_camp_1"
    q = get_campaign_queue(camp_id)
    assert isinstance(q, asyncio.Queue)
    assert camp_id in campaign_generators
    
    q2 = get_campaign_queue(camp_id)
    assert q is q2

@pytest.mark.asyncio
async def test_update_campaign_status():
    """Test updating campaign status puts items in the queue."""
    camp_id = "test_camp_2"
    await update_campaign_status(camp_id, "processing", progress=10)
    
    q = get_campaign_queue(camp_id)
    update = await q.get()
    assert isinstance(update, CampaignStatus)
    assert update.campaign_id == camp_id
    assert update.status == "processing"
    assert update.progress == 10

@pytest.mark.asyncio
async def test_campaign_status_generator_success():
    """Test generator yields status correctly and cleans up."""
    camp_id = "test_camp_3"
    
    async def populate():
        await update_campaign_status(camp_id, "processing", progress=50)
        await asyncio.sleep(0.01)
        await update_campaign_status(camp_id, "completed", progress=100)

    # Start population
    pop_task = asyncio.create_task(populate())
    
    results = []
    async for event in campaign_status_generator(camp_id):
        results.append(event)
    
    await pop_task
    
    assert len(results) == 2
    assert "event: status" in results[0]
    assert "processing" in results[0]
    assert "completed" in results[1]
    assert camp_id not in campaign_generators

@pytest.mark.asyncio
async def test_campaign_status_generator_failure():
    """Test generator handles failure status and cleans up."""
    camp_id = "test_camp_fail"
    
    async def populate():
        await update_campaign_status(camp_id, "failed", error="Something went wrong")

    pop_task = asyncio.create_task(populate())
    
    events = []
    async for event in campaign_status_generator(camp_id):
        events.append(event)
        
    await pop_task
    assert "failed" in events[0]
    assert "Something went wrong" in events[0]
    assert camp_id not in campaign_generators

@pytest.mark.asyncio
async def test_campaign_status_generator_ping():
    """Test generator yields ping on timeout."""
    camp_id = "test_camp_4"
    
    # Mock asyncio.wait_for to trigger timeout then cancel
    with patch("asyncio.wait_for", side_effect=[asyncio.TimeoutError(), asyncio.CancelledError()]):
        gen = campaign_status_generator(camp_id)
        events = []
        try:
            async for event in gen:
                events.append(event)
        except asyncio.CancelledError:
            pass
        
        assert any("event: ping" in e for e in events)

@pytest.mark.asyncio
async def test_campaign_status_generator_cancelled():
    """Test cleanup occurs on cancellation."""
    camp_id = "test_camp_5"
    get_campaign_queue(camp_id)
    assert camp_id in campaign_generators
    
    gen = campaign_status_generator(camp_id)
    iterator = gen.__aiter__()
    
    # Mock wait_for to raise CancelledError immediately
    with patch("asyncio.wait_for", side_effect=asyncio.CancelledError()):
        with pytest.raises(asyncio.CancelledError):
            await iterator.__anext__()
            
    assert camp_id not in campaign_generators

@pytest.mark.asyncio
async def test_stream_campaign_generation():
    """Test full simulated generation lifecycle."""
    camp_id = "test_camp_6"
    
    with patch("asyncio.sleep", return_value=None):
        task = asyncio.create_task(stream_campaign_generation(camp_id, "Jaipur", "Diwali", "Retail", "Hindi"))
        
        events = []
        async for event in campaign_status_generator(camp_id):
            events.append(event)
            
        await task
        
        # Processing steps (0, 20, 40, 70, 90) + Completed (100) = 6 events
        assert len(events) == 6
        assert "completed" in events[-1]

@pytest.mark.asyncio
async def test_campaign_stream_route():
    """Test the route function itself (unit test)."""
    mock_request = MagicMock(spec=Request)
    camp_id = "test_route_123"
    
    response = await campaign_stream(mock_request, camp_id)
    assert isinstance(response, StreamingResponse)
    assert response.media_type == "text/event-stream"
    assert response.headers["Cache-Control"] == "no-cache"

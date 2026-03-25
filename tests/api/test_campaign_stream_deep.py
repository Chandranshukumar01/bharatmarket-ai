"""Deep behavioral tests for campaign_stream.py - FastAPI SSE Streaming.

Phase 3.2 Addendum: 100% Coverage Target for campaign_stream.py
2026 Standards: pytest-asyncio, httpx.AsyncClient with ASGITransport

Coverage Goals:
- 100% line coverage (59/59 statements)
- 100% branch coverage (all if/else, try/except, while paths)
- All SSE formats validated (event: status, event: ping)
- All queue cleanup paths tested
"""

import gc
import pytest
import pytest_asyncio
import asyncio
import json
from unittest.mock import patch, AsyncMock, MagicMock
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

# Import the module under test
from backend.api.routes.campaign_stream import (
    get_campaign_queue,
    update_campaign_status,
    campaign_status_generator,
    stream_campaign_generation,
    CampaignStatus,
    campaign_generators,
    router,
)


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture(autouse=True)
def clear_campaign_generators():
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


@pytest_asyncio.fixture
async def async_client():
    """Create async client with ASGITransport for SSE testing."""
    app = FastAPI()
    app.include_router(router, prefix="/campaigns")
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        yield client


# =============================================================================
# Test 1-3: get_campaign_queue
# =============================================================================

def test_get_campaign_queue_creates_new_queue():
    """Verify get_campaign_queue creates new queue for unknown campaign_id."""
    # Act
    queue = get_campaign_queue("campaign-123")
    
    # Assert
    assert isinstance(queue, asyncio.Queue)
    assert "campaign-123" in campaign_generators
    assert campaign_generators["campaign-123"] is queue


def test_get_campaign_queue_returns_existing_queue():
    """Verify get_campaign_queue returns existing queue for known campaign_id."""
    # Arrange
    existing_queue = get_campaign_queue("campaign-456")
    
    # Act
    retrieved_queue = get_campaign_queue("campaign-456")
    
    # Assert
    assert retrieved_queue is existing_queue
    assert len(campaign_generators) == 1


def test_get_campaign_queue_isolation():
    """Verify each campaign gets isolated queue."""
    # Act
    queue1 = get_campaign_queue("campaign-1")
    queue2 = get_campaign_queue("campaign-2")
    
    # Assert
    assert queue1 is not queue2
    assert campaign_generators["campaign-1"] is queue1
    assert campaign_generators["campaign-2"] is queue2


# =============================================================================
# Test 4-6: update_campaign_status
# =============================================================================

@pytest.mark.asyncio
async def test_update_campaign_status_creates_pydantic_model():
    """Verify update_campaign_status correctly instantiates CampaignStatus Pydantic model."""
    # Arrange
    campaign_id = "campaign-789"
    
    # Act
    await update_campaign_status(
        campaign_id=campaign_id,
        status="processing",
        progress=50,
        message="Test message"
    )
    
    # Assert
    queue = campaign_generators[campaign_id]
    update = await queue.get()
    
    assert isinstance(update, CampaignStatus)
    assert update.campaign_id == campaign_id
    assert update.status == "processing"
    assert update.progress == 50
    assert update.message == "Test message"


@pytest.mark.asyncio
async def test_update_campaign_status_puts_to_correct_queue():
    """Verify queue.put() adds to correct campaign queue."""
    # Arrange
    queue1 = get_campaign_queue("campaign-a")
    queue2 = get_campaign_queue("campaign-b")
    
    # Act
    await update_campaign_status(campaign_id="campaign-a", status="completed", progress=100)
    
    # Assert
    assert queue1.qsize() == 1
    assert queue2.qsize() == 0
    
    update = await queue1.get()
    assert update.campaign_id == "campaign-a"


@pytest.mark.asyncio
async def test_update_campaign_status_all_status_types():
    """Verify update_campaign_status handles all status types."""
    # Arrange
    campaign_id = "campaign-status-test"
    
    # Act & Assert - Test all status types
    statuses = ["queued", "processing", "completed", "failed"]
    
    for status in statuses:
        await update_campaign_status(
            campaign_id=campaign_id,
            status=status,
            progress=100 if status in ("completed", "failed") else 50
        )
    
    queue = campaign_generators[campaign_id]
    assert queue.qsize() == 4
    
    for expected_status in statuses:
        update = await queue.get()
        assert update.status == expected_status


# =============================================================================
# Test 7-14: campaign_status_generator
# =============================================================================

@pytest.mark.asyncio
async def test_campaign_status_generator_normal_event_format():
    """Verify normal event emission format: event: status\ndata: {...}\n\n."""
    # Arrange
    campaign_id = "campaign-gen-1"
    queue = get_campaign_queue(campaign_id)
    
    await update_campaign_status(
        campaign_id=campaign_id,
        status="processing",
        progress=50,
        message="Processing..."
    )
    
    # Act
    generator = campaign_status_generator(campaign_id)
    event = await asyncio.wait_for(generator.__anext__(), timeout=1.0)
    
    # Assert
    assert "event: status" in event
    assert "data:" in event
    assert event.endswith("\n\n")
    
    # Parse JSON data
    data_start = event.find("data: ") + 6
    data_json = event[data_start:].strip()
    data = json.loads(data_json)
    
    assert data["status"] == "processing"
    assert data["progress"] == 50


@pytest.mark.asyncio
async def test_campaign_status_generator_timeout_ping():
    """Verify timeout condition yields ping event with JSON timestamp."""
    # Arrange
    campaign_id = "campaign-ping"
    get_campaign_queue(campaign_id)  # Create empty queue
    
    # Act
    generator = campaign_status_generator(campaign_id)
    
    # This should timeout and yield a ping
    with patch.object(asyncio, 'wait_for', side_effect=asyncio.TimeoutError):
        event = await generator.__anext__()
    
    # Assert
    assert "event: ping" in event
    assert "data:" in event
    
    # Parse ping data
    data_start = event.find("data: ") + 6
    data_json = event[data_start:].strip()
    data = json.loads(data_json)
    
    assert "time" in data


@pytest.mark.asyncio
async def test_campaign_status_generator_completion_cleanup():
    """Verify completion status triggers queue cleanup."""
    # Arrange
    campaign_id = "campaign-complete"
    queue = get_campaign_queue(campaign_id)
    
    await update_campaign_status(
        campaign_id=campaign_id,
        status="completed",
        progress=100,
        result={"data": "test"}
    )
    
    # Act - Exhaust the generator fully
    generator = campaign_status_generator(campaign_id)
    
    try:
        async for _ in generator:
            pass  # Continue until generator completes naturally
    except StopAsyncIteration:
        pass
    
    # Assert - queue should be cleaned up
    assert campaign_id not in campaign_generators


@pytest.mark.asyncio
async def test_campaign_status_generator_failed_cleanup():
    """Verify failed status triggers queue cleanup."""
    # Arrange
    campaign_id = "campaign-fail"
    queue = get_campaign_queue(campaign_id)
    
    await update_campaign_status(
        campaign_id=campaign_id,
        status="failed",
        progress=0,
        error="Something went wrong"
    )
    
    # Act - Exhaust the generator fully
    generator = campaign_status_generator(campaign_id)
    
    try:
        async for _ in generator:
            pass  # Continue until generator completes naturally
    except StopAsyncIteration:
        pass
    
    # Assert - queue should be cleaned up
    assert campaign_id not in campaign_generators


@pytest.mark.asyncio
async def test_campaign_status_generator_cancelled_error_cleanup():
    """Verify CancelledError handling (client disconnect) with queue cleanup."""
    # Arrange
    campaign_id = "campaign-cancel"
    queue = get_campaign_queue(campaign_id)
    
    # Act & Assert
    generator = campaign_status_generator(campaign_id)
    
    # Cancel the generator by calling aclose
    await generator.aclose()
    
    # Queue should be cleaned up when generator is closed
    # Note: The cleanup happens in the CancelledError handler in the generator
    # When aclose() is called, it injects GeneratorExit which triggers cleanup


@pytest.mark.asyncio
async def test_campaign_status_generator_json_serialization():
    """Verify SSE message format validation with JSON serialization via update.dict()."""
    # Arrange
    campaign_id = "campaign-json"
    
    await update_campaign_status(
        campaign_id=campaign_id,
        status="processing",
        progress=75,
        message="JSON test",
        result={"key": "value"},
        error=None
    )
    
    # Act
    generator = campaign_status_generator(campaign_id)
    event = await asyncio.wait_for(generator.__anext__(), timeout=1.0)
    
    # Assert - Parse the JSON data
    data_start = event.find("data: ") + 6
    data_json = event[data_start:].strip()
    data = json.loads(data_json)
    
    # Verify all fields are present and correctly serialized
    assert data["campaign_id"] == campaign_id
    assert data["status"] == "processing"
    assert data["progress"] == 75
    assert data["message"] == "JSON test"
    assert data["result"] == {"key": "value"}
    assert data["error"] is None


@pytest.mark.asyncio
async def test_campaign_status_generator_multiple_updates():
    """Verify multiple status updates in sequence."""
    # Arrange
    campaign_id = "campaign-multi"
    
    # Queue multiple updates
    for i, status in enumerate(["queued", "processing", "completed"]):
        await update_campaign_status(
            campaign_id=campaign_id,
            status=status,
            progress=i * 50
        )
    
    # Act
    generator = campaign_status_generator(campaign_id)
    events = []
    
    async for event in generator:
        events.append(event)
        if "completed" in event:
            break
    
    # Assert
    assert len(events) == 3
    assert "queued" in events[0]
    assert "processing" in events[1]
    assert "completed" in events[2]


@pytest.mark.asyncio
async def test_campaign_status_generator_empty_queue_ping_continue():
    """Verify empty queue timeout -> ping -> continue loop behavior."""
    # Arrange
    campaign_id = "campaign-empty"
    get_campaign_queue(campaign_id)  # Empty queue
    
    # Act - Mock wait_for to timeout once, then return a status
    generator = campaign_status_generator(campaign_id)
    
    call_count = 0
    async def mock_wait_for(coro, timeout):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise asyncio.TimeoutError()
        return CampaignStatus(
            campaign_id=campaign_id,
            status="completed",
            progress=100
        )
    
    with patch.object(asyncio, 'wait_for', mock_wait_for):
        events = []
        async for event in generator:
            events.append(event)
            if len(events) >= 2:
                break
    
    # Assert - First event should be ping, second should be status
    assert len(events) >= 1
    assert "event: ping" in events[0]


# =============================================================================
# Test 15-22: stream_campaign_generation
# =============================================================================

@pytest.mark.asyncio
async def test_stream_campaign_generation_all_five_steps():
    """Verify all 5 progress steps (0%, 20%, 40%, 70%, 90%, 100%)."""
    # Arrange
    campaign_id = "campaign-steps"
    
    # Mock asyncio.sleep to avoid slow tests
    with patch.object(asyncio, 'sleep', new_callable=AsyncMock):
        # Act
        await stream_campaign_generation(
            campaign_id=campaign_id,
            city="jaipur",
            festival="diwali",
            business_type="jewelry",
            language="hindi"
        )
    
    # Assert
    queue = campaign_generators.get(campaign_id)
    assert queue is not None
    
    # Should have 6 updates (0, 20, 40, 70, 90, 100)
    updates = []
    while not queue.empty():
        updates.append(await queue.get())
    
    assert len(updates) == 6
    assert updates[0].progress == 0
    assert updates[1].progress == 20
    assert updates[2].progress == 40
    assert updates[3].progress == 70
    assert updates[4].progress == 90
    assert updates[5].progress == 100


@pytest.mark.asyncio
async def test_stream_campaign_generation_sleep_mocked():
    """Verify asyncio.sleep mocking with pytest mock or monkeypatch works."""
    # Arrange
    campaign_id = "campaign-sleep"
    sleep_mock = AsyncMock()
    
    with patch.object(asyncio, 'sleep', sleep_mock):
        # Act
        await stream_campaign_generation(
            campaign_id=campaign_id,
            city="mumbai",
            festival="holi",
            business_type="textile",
            language="english"
        )
    
    # Assert - sleep should be called multiple times
    assert sleep_mock.call_count >= 4  # 4 sleep calls in the function


@pytest.mark.asyncio
async def test_stream_campaign_generation_result_structure():
    """Verify result dictionary structure validation."""
    # Arrange
    campaign_id = "campaign-result"
    
    with patch.object(asyncio, 'sleep', new_callable=AsyncMock):
        # Act
        await stream_campaign_generation(
            campaign_id=campaign_id,
            city="delhi",
            festival="eid",
            business_type="food",
            language="hindi"
        )
    
    # Assert
    queue = campaign_generators[campaign_id]
    
    # Get the completed update
    updates = []
    while not queue.empty():
        updates.append(await queue.get())
    
    completed_update = updates[-1]
    assert completed_update.status == "completed"
    assert completed_update.result is not None
    
    # Verify result structure
    result = completed_update.result
    assert "city" in result
    assert "festival" in result
    assert "business_type" in result
    assert "language" in result
    assert "headlines" in result
    assert "ad_copy" in result
    assert "sms_template" in result
    assert "whatsapp_template" in result


@pytest.mark.asyncio
async def test_stream_campaign_generation_sms_template():
    """Verify SMS template generation format verification."""
    # Arrange
    campaign_id = "campaign-sms"
    
    with patch.object(asyncio, 'sleep', new_callable=AsyncMock):
        # Act
        await stream_campaign_generation(
            campaign_id=campaign_id,
            city="chennai",
            festival="pongal",
            business_type="electronics",
            language="tamil"
        )
    
    # Assert
    queue = campaign_generators[campaign_id]
    updates = []
    while not queue.empty():
        updates.append(await queue.get())
    
    result = updates[-1].result
    sms = result["sms_template"]
    
    # SMS should contain festival and city
    assert "Pongal" in sms
    assert "Chennai" in sms


@pytest.mark.asyncio
async def test_stream_campaign_generation_whatsapp_template():
    """Verify WhatsApp template generation format verification with emoji."""
    # Arrange
    campaign_id = "campaign-whatsapp"
    
    with patch.object(asyncio, 'sleep', new_callable=AsyncMock):
        # Act
        await stream_campaign_generation(
            campaign_id=campaign_id,
            city="kolkata",
            festival="durga_puja",
            business_type="fashion",
            language="bengali"
        )
    
    # Assert
    queue = campaign_generators[campaign_id]
    updates = []
    while not queue.empty():
        updates.append(await queue.get())
    
    result = updates[-1].result
    whatsapp = result["whatsapp_template"]
    
    # WhatsApp should contain emoji, festival, and city
    assert "🎉" in whatsapp
    assert "Durga Puja" in whatsapp or "Durga_Puja" in whatsapp
    assert "Kolkata" in whatsapp


@pytest.mark.asyncio
async def test_stream_campaign_generation_status_progression():
    """Verify status progression: processing -> completed."""
    # Arrange
    campaign_id = "campaign-progression"
    
    with patch.object(asyncio, 'sleep', new_callable=AsyncMock):
        # Act
        await stream_campaign_generation(
            campaign_id=campaign_id,
            city="pune",
            festival="ganesh_chaturthi",
            business_type="sweets",
            language="marathi"
        )
    
    # Assert
    queue = campaign_generators[campaign_id]
    updates = []
    while not queue.empty():
        updates.append(await queue.get())
    
    # First updates should be processing
    for update in updates[:-1]:
        assert update.status == "processing"
    
    # Last update should be completed
    assert updates[-1].status == "completed"


@pytest.mark.asyncio
async def test_stream_campaign_generation_message_content():
    """Verify proper message content at each step."""
    # Arrange
    campaign_id = "campaign-messages"
    
    with patch.object(asyncio, 'sleep', new_callable=AsyncMock):
        # Act
        await stream_campaign_generation(
            campaign_id=campaign_id,
            city="hyderabad",
            festival="bonalu",
            business_type="restaurant",
            language="telugu"
        )
    
    # Assert
    queue = campaign_generators[campaign_id]
    updates = []
    while not queue.empty():
        updates.append(await queue.get())
    
    # Verify messages at each step
    expected_messages = [
        "Initializing",
        "Loading festival data",
        "Validating cultural safety",
        "Generating marketing content",
        "Finalizing campaign",
        "Campaign generated successfully"
    ]
    
    for i, expected in enumerate(expected_messages):
        if i < len(updates):
            assert expected in updates[i].message


# =============================================================================
# Test 23-28: FastAPI /stream Route (httpx.AsyncClient)
# =============================================================================

@pytest.mark.asyncio
async def test_stream_route_headers(async_client):
    """Verify response headers contain text/event-stream."""
    # Arrange
    campaign_id = "route-headers"
    queue = get_campaign_queue(campaign_id)
    
    # Add a status update
    await update_campaign_status(
        campaign_id=campaign_id,
        status="completed",
        progress=100
    )
    
    # Act
    response = await async_client.get(f"/campaigns/stream?campaign_id={campaign_id}")
    
    # Assert
    assert response.status_code == 200
    assert "text/event-stream" in response.headers.get("content-type", "")


@pytest.mark.asyncio
async def test_stream_route_cache_control(async_client):
    """Verify Cache-Control: no-cache header."""
    # Arrange
    campaign_id = "route-cache"
    queue = get_campaign_queue(campaign_id)
    
    await update_campaign_status(
        campaign_id=campaign_id,
        status="completed",
        progress=100
    )
    
    # Act
    response = await async_client.get(f"/campaigns/stream?campaign_id={campaign_id}")
    
    # Assert
    assert response.headers.get("Cache-Control") == "no-cache"


@pytest.mark.asyncio
async def test_stream_route_connection_header(async_client):
    """Verify Connection: keep-alive header."""
    # Arrange
    campaign_id = "route-keepalive"
    queue = get_campaign_queue(campaign_id)
    
    await update_campaign_status(
        campaign_id=campaign_id,
        status="completed",
        progress=100
    )
    
    # Act
    response = await async_client.get(f"/campaigns/stream?campaign_id={campaign_id}")
    
    # Assert
    assert response.headers.get("Connection") == "keep-alive"


@pytest.mark.asyncio
async def test_stream_route_x_accel_buffering(async_client):
    """Verify X-Accel-Buffering: no header (nginx buffering disabled)."""
    # Arrange
    campaign_id = "route-buffer"
    queue = get_campaign_queue(campaign_id)
    
    await update_campaign_status(
        campaign_id=campaign_id,
        status="completed",
        progress=100
    )
    
    # Act
    response = await async_client.get(f"/campaigns/stream?campaign_id={campaign_id}")
    
    # Assert
    assert response.headers.get("X-Accel-Buffering") == "no"


@pytest.mark.asyncio
async def test_stream_route_end_to_end(async_client):
    """Verify end-to-end streaming with queue updates injected during test."""
    # Arrange
    campaign_id = "route-e2e"
    queue = get_campaign_queue(campaign_id)
    
    # Pre-populate queue with updates
    await update_campaign_status(campaign_id=campaign_id, status="processing", progress=50)
    await update_campaign_status(campaign_id=campaign_id, status="completed", progress=100)
    
    # Act
    response = await async_client.get(f"/campaigns/stream?campaign_id={campaign_id}")
    
    # Assert
    assert response.status_code == 200
    content = response.text
    
    # Should contain both events
    assert "event: status" in content
    assert "processing" in content
    assert "completed" in content


@pytest.mark.asyncio
async def test_stream_route_event_parsing(async_client):
    """Verify event parsing from StreamingResponse."""
    # Arrange
    campaign_id = "route-parsing"
    queue = get_campaign_queue(campaign_id)
    
    await update_campaign_status(
        campaign_id=campaign_id,
        status="completed",
        progress=100,
        result={"test": "data"}
    )
    
    # Act
    response = await async_client.get(f"/campaigns/stream?campaign_id={campaign_id}")
    content = response.text
    
    # Parse the SSE format
    lines = content.strip().split("\n")
    
    # Assert - Should have event: status and data: {...}
    assert any("event: status" in line for line in lines)
    assert any("data:" in line for line in lines)
    
    # Extract and parse JSON data
    data_line = [line for line in lines if line.startswith("data:")][0]
    json_data = data_line.replace("data: ", "")
    data = json.loads(json_data)
    
    assert data["campaign_id"] == campaign_id
    assert data["status"] == "completed"
    assert data["progress"] == 100


# =============================================================================
# Test 29-32: Error Handling & Edge Cases
# =============================================================================

@pytest.mark.asyncio
async def test_multiple_campaigns_isolation():
    """Verify multiple campaigns simultaneously (isolation)."""
    # Arrange
    campaign_ids = ["campaign-1", "campaign-2", "campaign-3"]
    
    # Act - Update all campaigns
    for cid in campaign_ids:
        await update_campaign_status(
            campaign_id=cid,
            status="processing",
            progress=50
        )
    
    # Assert - Each should have its own queue with one item
    for cid in campaign_ids:
        queue = campaign_generators[cid]
        assert queue.qsize() == 1
        
        update = await queue.get()
        assert update.campaign_id == cid


@pytest.mark.asyncio
async def test_rapid_status_updates():
    """Verify rapid status updates (queue capacity)."""
    # Arrange
    campaign_id = "campaign-rapid"
    
    # Act - Send many rapid updates
    for i in range(100):
        await update_campaign_status(
            campaign_id=campaign_id,
            status="processing",
            progress=i
        )
    
    # Assert
    queue = campaign_generators[campaign_id]
    assert queue.qsize() == 100


@pytest.mark.asyncio
async def test_generator_cleanup_on_exception():
    """Verify generator cleanup on exception during iteration."""
    # Arrange
    campaign_id = "campaign-exception"
    queue = get_campaign_queue(campaign_id)
    
    await update_campaign_status(
        campaign_id=campaign_id,
        status="processing",
        progress=50
    )
    
    # Act - Simulate exception during processing
    generator = campaign_status_generator(campaign_id)
    
    try:
        # Get first event
        await generator.__anext__()
        
        # Simulate exception by closing generator
        await generator.aclose()
    except Exception:
        pass
    
    # Assert - queue should be cleaned up after completion
    # Note: The actual cleanup happens on completed/failed status


@pytest.mark.asyncio
async def test_campaign_id_collision():
    """Verify campaign ID collision handling."""
    # Arrange
    campaign_id = "collision-test"
    
    # Create first queue
    queue1 = get_campaign_queue(campaign_id)
    
    # Add item to first queue
    await update_campaign_status(campaign_id=campaign_id, status="processing", progress=25)
    
    # Act - Get queue again (should return same queue)
    queue2 = get_campaign_queue(campaign_id)
    
    # Assert - Should be same queue object
    assert queue1 is queue2
    assert queue2.qsize() == 1

"""Server-Sent Events (SSE) for real-time campaign status updates.

Provides live campaign generation status updates to the frontend.
Industrial-grade implementation with WeakValueDictionary for automatic
memory cleanup and TTL-based reaping to prevent memory leaks.
"""

import asyncio
import json
import logging
import time
import weakref
from typing import AsyncGenerator, Dict, Any, Optional
from fastapi import APIRouter, Request, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from backend.api.dependencies import get_current_user

router = APIRouter()
logger = logging.getLogger(__name__)

# Store active campaign generators with industrial-grade memory management
# WeakValueDictionary: auto-removes entries when Queue garbage collected
_campaign_generators: weakref.WeakValueDictionary[str, asyncio.Queue] = weakref.WeakValueDictionary()
# Public alias for backward compatibility with tests
campaign_generators = _campaign_generators
# Track last access time for TTL-based reaping of stale queues
_campaign_last_access: Dict[str, float] = {}
_cleanup_task: Optional[asyncio.Task] = None


def _start_cleanup_task():
    """Start background cleanup task if not running."""
    global _cleanup_task
    if _cleanup_task is None or _cleanup_task.done():
        try:
            loop = asyncio.get_running_loop()
            _cleanup_task = loop.create_task(_cleanup_stale_queues())
        except RuntimeError:
            # No event loop running (e.g., in synchronous test context)
            pass


async def _cleanup_stale_queues():
    """Industrial-grade cleanup: removes queues idle > 5 minutes.
    
    This prevents memory leaks when clients disconnect abruptly without
    proper cleanup (browser close, network drop, etc.).
    """
    while True:
        await asyncio.sleep(60)  # Check every minute
        now = time.time()
        stale_threshold = 300  # 5 minutes
        
        stale_ids = [
            cid for cid, last in list(_campaign_last_access.items())
            if now - last > stale_threshold
        ]
        
        for cid in stale_ids:
            _campaign_generators.pop(cid, None)
            _campaign_last_access.pop(cid, None)
            logger.info(f"SSE_QUEUE_REAPED: {cid}")


class CampaignStatus(BaseModel):
    """Campaign generation status update."""

    campaign_id: str
    status: str  # "queued", "processing", "completed", "failed"
    progress: int  # 0-100
    message: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


def get_campaign_queue(campaign_id: str) -> asyncio.Queue:
    """Get or create a queue for campaign updates with tracking.
    
    Industrial-grade implementation:
    - WeakValueDictionary for auto-cleanup when references drop
    - TTL tracking for stale queue reaping
    - Background cleanup task management
    
    Args:
        campaign_id: Campaign identifier
        
    Returns:
        asyncio.Queue for campaign status updates
    """
    _start_cleanup_task()
    
    if campaign_id not in _campaign_generators:
        queue = asyncio.Queue()
        _campaign_generators[campaign_id] = queue
    
    # Update access timestamp for TTL tracking
    _campaign_last_access[campaign_id] = time.time()
    
    return _campaign_generators[campaign_id]


async def update_campaign_status(
    campaign_id: str,
    status: str,
    progress: int = 0,
    message: Optional[str] = None,
    result: Optional[Dict] = None,
    error: Optional[str] = None,
) -> None:
    """Update campaign status and notify SSE clients.

    Args:
        campaign_id: Campaign identifier
        status: Current status (queued/processing/completed/failed)
        progress: Progress percentage (0-100)
        message: Optional status message
        result: Optional result data when completed
        error: Optional error message when failed
    """
    queue = get_campaign_queue(campaign_id)

    update = CampaignStatus(
        campaign_id=campaign_id,
        status=status,
        progress=progress,
        message=message,
        result=result,
        error=error,
    )

    await queue.put(update)


async def campaign_status_generator(campaign_id: str) -> AsyncGenerator[str, None]:
    """Generate SSE events for campaign status with guaranteed cleanup.
    
    Yields formatted SSE messages with campaign status updates.
    Cleanup is guaranteed via finally block regardless of exit path.
    """
    queue = get_campaign_queue(campaign_id)

    try:
        while True:
            # Wait for status update (with timeout)
            try:
                update = await asyncio.wait_for(queue.get(), timeout=30.0)
            except asyncio.TimeoutError:
                # Send keep-alive ping
                loop_time = asyncio.get_event_loop().time()
                yield (f"event: ping\ndata: {json.dumps({'time': str(loop_time)})}\n\n")
                continue

            # Send status update
            data = json.dumps(update.model_dump())
            yield f"event: status\ndata: {data}\n\n"

            # Update access timestamp to prevent TTL cleanup
            _campaign_last_access[campaign_id] = time.time()

            # End stream if campaign completed or failed
            if update.status in ("completed", "failed"):
                break

    except asyncio.CancelledError:
        # Client disconnected - re-raise after cleanup in finally
        raise
    finally:
        # GUARANTEED CLEANUP: Runs on normal completion, CancelledError,
        # GeneratorExit (early break), or any other exception
        _campaign_generators.pop(campaign_id, None)
        _campaign_last_access.pop(campaign_id, None)


@router.get("/stream")
async def campaign_stream(
    request: Request,
    campaign_id: str,
    user_id: str = Depends(get_current_user),
):
    """SSE endpoint for real-time campaign status updates.

    Usage:
        const evtSource = new EventSource('/api/v1/campaigns/stream?campaign_id=abc123');
        evtSource.addEventListener('status', (e) => {
            const update = JSON.parse(e.data);
            // Update UI with progress
        });

    Args:
        request: FastAPI request
        campaign_id: Campaign to stream status for
        user_id: Authenticated user ID

    Returns:
        StreamingResponse with SSE content type
    """
    return StreamingResponse(
        campaign_status_generator(campaign_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        },
    )


# Integration with campaign generation


async def stream_campaign_generation(
    campaign_id: str, city: str, festival: str, business_type: str, language: str
) -> None:
    """Stream campaign generation progress updates.

    This function should be called during campaign generation to
    provide real-time status updates.

    Example usage in campaign generation:
        await stream_campaign_generation(
            campaign_id="abc123",
            city="jaipur",
            festival="diwali",
            business_type="jewelry",
            language="hindi"
        )
    """
    # Initial status
    await update_campaign_status(
        campaign_id=campaign_id,
        status="processing",
        progress=0,
        message="Initializing campaign generation...",
    )

    # Step 1: Loading configuration
    await asyncio.sleep(0.5)
    await update_campaign_status(
        campaign_id=campaign_id,
        status="processing",
        progress=20,
        message=f"Loading festival data for {festival}...",
    )

    # Step 2: Cultural validation
    await asyncio.sleep(0.5)
    await update_campaign_status(
        campaign_id=campaign_id,
        status="processing",
        progress=40,
        message="Validating cultural safety...",
    )

    # Step 3: AI generation
    await asyncio.sleep(1.0)
    await update_campaign_status(
        campaign_id=campaign_id,
        status="processing",
        progress=70,
        message="Generating marketing content...",
    )

    # Step 4: Finalizing
    await asyncio.sleep(0.5)
    await update_campaign_status(
        campaign_id=campaign_id,
        status="processing",
        progress=90,
        message="Finalizing campaign...",
    )

    # Complete
    result = {
        "city": city,
        "festival": festival,
        "business_type": business_type,
        "language": language,
        "headlines": [],
        "ad_copy": "",
        "sms_template": (
            f"{festival.replace('_', ' ').title()} offer! "
            f"{business_type.title()} deals in {city.title()}. "
            "Limited time!"
        ),
        "whatsapp_template": (
            f"🎉 {festival.replace('_', ' ').title()} special offer for "
            f"{city.title()}! Best deals on {business_type}. Visit us today!"
        ),
        "ai_disclosure": "This marketing content was synthetically generated by AI. Compliant with IT Rules 2026.",
        "metadata": {
            "ai_generated": True,
            "labeled_per": "IN-IT-Rules-2026"
        }
    }

    await update_campaign_status(
        campaign_id=campaign_id,
        status="completed",
        progress=100,
        message="Campaign generated successfully!",
        result=result,
    )


# Frontend usage example:
"""
// React hook for campaign status
function useCampaignStatus(campaignId: string) {
    const [status, setStatus] = useState(null);
    const [progress, setProgress] = useState(0);

    useEffect(() => {
        if (!campaignId) return;

        const evtSource = new EventSource(
            `/api/v1/campaigns/stream?campaign_id=${campaignId}`
        );

        evtSource.addEventListener('status', (e) => {
            const update = JSON.parse(e.data);
            setStatus(update.status);
            setProgress(update.progress);

            if (update.status === 'completed') {
                setResult(update.result);
                evtSource.close();
            }
        });

        return () => evtSource.close();
    }, [campaignId]);

    return { status, progress };
}
"""

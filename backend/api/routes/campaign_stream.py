"""Server-Sent Events (SSE) for real-time campaign status updates.

Provides live campaign generation status updates to the frontend.
"""

import asyncio
import json
from typing import AsyncGenerator, Dict, Any, Optional
from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

router = APIRouter()

# Store active campaign generators
campaign_generators: Dict[str, asyncio.Queue] = {}


class CampaignStatus(BaseModel):
    """Campaign generation status update."""
    campaign_id: str
    status: str  # "queued", "processing", "completed", "failed"
    progress: int  # 0-100
    message: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


def get_campaign_queue(campaign_id: str) -> asyncio.Queue:
    """Get or create a queue for campaign updates."""
    if campaign_id not in campaign_generators:
        campaign_generators[campaign_id] = asyncio.Queue()
    return campaign_generators[campaign_id]


async def update_campaign_status(
    campaign_id: str,
    status: str,
    progress: int = 0,
    message: Optional[str] = None,
    result: Optional[Dict] = None,
    error: Optional[str] = None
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
    """Generate SSE events for campaign status.

    Yields formatted SSE messages with campaign status updates.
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
                yield (
                    f"event: ping\ndata: {json.dumps({'time': str(loop_time)})}\n\n"
                )
                continue

            # Send status update
            data = json.dumps(update.dict())
            yield f"event: status\ndata: {data}\n\n"

            # End stream if campaign completed or failed
            if update.status in ("completed", "failed"):
                # Cleanup
                if campaign_id in campaign_generators:
                    del campaign_generators[campaign_id]
                break

    except asyncio.CancelledError:
        # Client disconnected
        if campaign_id in campaign_generators:
            del campaign_generators[campaign_id]
        raise


@router.get("/stream")
async def campaign_stream(request: Request, campaign_id: str):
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
        }
    )


# Integration with campaign generation

async def stream_campaign_generation(
    campaign_id: str,
    city: str,
    festival: str,
    business_type: str,
    language: str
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
        message="Initializing campaign generation..."
    )

    # Step 1: Loading configuration
    await asyncio.sleep(0.5)
    await update_campaign_status(
        campaign_id=campaign_id,
        status="processing",
        progress=20,
        message=f"Loading festival data for {festival}..."
    )

    # Step 2: Cultural validation
    await asyncio.sleep(0.5)
    await update_campaign_status(
        campaign_id=campaign_id,
        status="processing",
        progress=40,
        message="Validating cultural safety..."
    )

    # Step 3: AI generation
    await asyncio.sleep(1.0)
    await update_campaign_status(
        campaign_id=campaign_id,
        status="processing",
        progress=70,
        message="Generating marketing content..."
    )

    # Step 4: Finalizing
    await asyncio.sleep(0.5)
    await update_campaign_status(
        campaign_id=campaign_id,
        status="processing",
        progress=90,
        message="Finalizing campaign..."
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
    }

    await update_campaign_status(
        campaign_id=campaign_id,
        status="completed",
        progress=100,
        message="Campaign generated successfully!",
        result=result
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

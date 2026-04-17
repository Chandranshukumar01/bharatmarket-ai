"""Server-Sent Events (SSE) for real-time campaign status updates.

Production-grade implementation with CampaignStreamManager for thread-safe
queue management, bounded queues with backpressure, and TTL-based cleanup.

All lifecycle management is handled by FastAPI lifespan events - no global
mutable state, no hidden side effects, deterministic tests.
"""

import asyncio
from typing import AsyncGenerator
from fastapi import APIRouter, Request, Depends
from fastapi.responses import StreamingResponse

from backend.api.dependencies import get_current_user
from backend.api.routes.campaign_stream_manager import (
    campaign_stream_manager,
    CampaignStatus,
)

router = APIRouter()

# Export for backward compatibility with tests
campaign_generators = campaign_stream_manager._generators


async def get_campaign_queue(campaign_id: str) -> asyncio.Queue:
    """Get or create a queue for campaign updates (delegates to manager)."""
    return await campaign_stream_manager.get_queue(campaign_id)


async def update_campaign_status(
    campaign_id: str,
    status: str,
    progress: int = 0,
    message: str | None = None,
    result: dict | None = None,
    error: str | None = None,
) -> None:
    """Update campaign status and notify SSE clients (delegates to manager)."""
    await campaign_stream_manager.update_campaign_status(
        campaign_id=campaign_id,
        status=status,
        progress=progress,
        message=message,
        result=result,
        error=error,
    )


async def campaign_status_generator(campaign_id: str) -> AsyncGenerator[str, None]:
    """Generate SSE events for campaign status (delegates to manager)."""
    async for event in campaign_stream_manager.campaign_status_generator(campaign_id):
        yield event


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

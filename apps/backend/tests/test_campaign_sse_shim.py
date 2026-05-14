import json
from unittest.mock import AsyncMock, patch

import pytest


@pytest.fixture
def mock_validators_shim():
    with (
        patch("backend.api.routes.campaigns.generate.validate_city", return_value="mumbai"),
        patch("backend.api.routes.campaigns.generate.validate_festival", return_value="diwali"),
        patch(
            "backend.api.routes.campaigns.generate.validate_business_type", return_value="jewelry"
        ),
        patch("backend.api.routes.campaigns.generate.validate_languages", return_value=["hi"]),
    ):
        yield


@pytest.mark.asyncio
async def test_generate_campaign_stream_sse_frames(async_client, mock_validators_shim):
    """
    Test the legacy compatibility adapter (POST /generate/stream) to ensure
    exact SSE framing semantics expected by the frontend.
    """
    mock_res = {
        "cultural_score": 0.85,
        "templates": {"whatsapp": {"hi": "Test Message"}},
        "expected_roi": 1.5,
    }

    with patch(
        "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
        AsyncMock(return_value=mock_res),
    ):
        request_payload = {
            "city": "Mumbai",
            "festival": "Diwali",
            "business_type": "Jewelry",
            "budget": 50000,
            "languages": ["hi"],
            "tone": "celebratory",
        }

        # Using standard request, not an event stream client directly, to manually verify frames
        response = await async_client.post(
            "/api/v1/campaigns/generate/stream",
            json=request_payload,
        )

        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]

        # Validate headers prevent caching and chunk coalescing (Render proxy requirements)
        assert response.headers.get("Cache-Control") == "no-cache"
        assert response.headers.get("X-Accel-Buffering") == "no"

        # Parse lines manually to ensure strict protocol
        lines = [line.strip() for line in response.text.strip().split("\n") if line.strip()]

        # Filter for data events
        data_events = [line[5:] for line in lines if line.startswith("data: ")]

        assert len(data_events) > 0, "No data events emitted"

        # 1. Assert exact SSE frames: type=token
        first_event = json.loads(data_events[0])
        assert first_event["type"] == "token"
        assert "orchestration" in first_event["content"]

        # 2. Assert stream termination semantics: type=complete
        last_event = json.loads(data_events[-1])
        assert last_event["type"] == "complete"
        assert "result" in last_event
        assert last_event["result"]["cultural_score"] == 0.85


@pytest.mark.asyncio
async def test_generate_campaign_stream_sse_error_frames(async_client, mock_validators_shim):
    """
    Test error frame shapes emitted by the SSE adapter when downstream fails.
    """
    with patch(
        "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
        AsyncMock(side_effect=Exception("Orchestration failed simulated error")),
    ):
        request_payload = {
            "city": "Mumbai",
            "festival": "Diwali",
            "business_type": "Jewelry",
            "budget": 50000,
            "languages": ["hi"],
            "tone": "celebratory",
        }

        response = await async_client.post(
            "/api/v1/campaigns/generate/stream",
            json=request_payload,
        )

        assert (
            response.status_code == 200
        )  # SSE endpoints return 200 before errors happen mid-stream

        lines = [line.strip() for line in response.text.strip().split("\n") if line.strip()]
        data_events = [line[5:] for line in lines if line.startswith("data: ")]

        last_event = json.loads(data_events[-1])
        assert last_event["type"] == "token"
        assert "System Error" in last_event["content"]
        assert "Orchestration failed simulated error" in last_event["content"]

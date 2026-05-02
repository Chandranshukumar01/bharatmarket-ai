import pytest
import asyncio
from unittest.mock import patch, AsyncMock
from backend.api.routes.campaign_stream import update_campaign_status

# Use client fixture from conftest.py with auth headers


@pytest.fixture
def mock_validators():
    with patch(
        "backend.api.routes.campaigns.generate.validate_city", return_value="mumbai"
    ), patch(
        "backend.api.routes.campaigns.generate.validate_festival", return_value="diwali"
    ), patch(
        "backend.api.routes.campaigns.generate.validate_business_type",
        return_value="jewelry",
    ), patch(
        "backend.api.routes.campaigns.generate.validate_languages",
        return_value=["hi", "en"],
    ), patch(
        "backend.api.routes.campaigns.generate.validate_channels",
        return_value=["whatsapp", "sms"],
    ):
        yield


@pytest.mark.asyncio
async def test_generate_campaign_budget_error(async_client, mock_validators):
    # line 83
    response = await async_client.post(
        "/api/v1/campaigns/generate",
        json={
            "city": "Mumbai",
            "festival": "Diwali",
            "business_type": "Jewelry",
            "budget": 0,  # Invalid budget
            "languages": ["hi"],
            "channels": ["whatsapp"],
            "tone": "celebratory",
        },
    )
    assert response.status_code == 422
    # FastAPI validation error - check for budget-related error
    response_text = response.text
    assert "budget" in response_text.lower() or "greater than" in response_text.lower()


@pytest.mark.asyncio
async def test_generate_campaign_success_parallel(async_client, mock_validators):
    # lines 49-324
    mock_res = {
        "cultural_score": 0.85,
        "expected_roi": 1.5,
        "draft": {"whatsapp_text": "Greetings", "sms_text": "Limited offer"},
        "timeline": {"phase1": "prep"},
        "budget_allocation": {"ads": 0.8},
        "validation": {"checks": {"cultural_accuracy": True}, "warnings": []},
        "message": "Generic Message",
    }

    with patch(
        "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
        AsyncMock(return_value=mock_res),
    ), patch("backend.api.routes.campaigns.generate.record_campaign"), patch(
        "backend.api.routes.campaigns.generate.save_campaign_run", AsyncMock()
    ), patch("backend.api.routes.campaigns.generate.record_campaign_node"), patch(
        "backend.api.routes.campaigns.generate.get_email_service"
    ), patch("backend.api.routes.campaigns.generate.get_whatsapp_service"), patch(
        "backend.api.routes.campaigns.generate.get_webhook_service"
    ), patch("backend.api.routes.campaigns.generate.get_search_service"):
        response = await async_client.post(
            "/api/v1/campaigns/generate",
            json={
                "city": "Mumbai",
                "festival": "Diwali",
                "business_type": "Jewelry",
                "budget": 50000,
                "languages": ["hi", "en"],
                "channels": ["whatsapp", "sms"],
                "tone": "celebratory",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["cultural_validation"]["score"] == 0.85
        assert "whatsapp" in data["templates"]
        assert "hi" in data["templates"]["whatsapp"]


@pytest.mark.asyncio
async def test_generate_campaign_partial_failure(async_client, mock_validators):
    # lines 124-130
    def side_effect(language, **kwargs):
        if language == "hi":
            return {"cultural_score": 0.8}
        raise Exception("Generation Failed for EN")

    with patch(
        "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
        side_effect=side_effect,
    ), patch(
        "backend.api.routes.campaigns.generate.save_campaign_run", AsyncMock()
    ), patch("backend.api.routes.campaigns.generate.record_campaign"):
        response = await async_client.post(
            "/api/v1/campaigns/generate",
            json={
                "city": "Mumbai",
                "festival": "Diwali",
                "business_type": "Jewelry",
                "budget": 50000,
                "languages": ["hi", "en"],
                "channels": ["whatsapp"],
                "tone": "celebratory",
            },
        )
        assert response.status_code == 200
        data = response.json()
        # Only "hi" should have templates
        assert "hi" in data["templates"]["whatsapp"]
        assert "en" not in data["templates"]["whatsapp"]


@pytest.mark.asyncio
async def test_generate_campaign_persistence_error(async_client, mock_validators):
    # lines 194-195
    mock_res = {"cultural_score": 0.5}
    with patch(
        "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
        AsyncMock(return_value=mock_res),
    ), patch(
        "backend.api.routes.campaigns.generate.save_campaign_run",
        AsyncMock(side_effect=Exception("DB Error")),
    ), patch("backend.api.routes.campaigns.generate.record_campaign"):
        # Should catch exception at 194-195 and still return 200 (resilient)
        response = await async_client.post(
            "/api/v1/campaigns/generate",
            json={
                "city": "Mumbai",
                "festival": "Diwali",
                "business_type": "Jewelry",
                "budget": 1000,
                "languages": ["hi"],
                "channels": ["whatsapp"],
            },
        )
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_generate_campaign_notification_error(async_client, mock_validators):
    # line 262-263
    mock_res = {"cultural_score": 0.9}
    with patch(
        "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
        AsyncMock(return_value=mock_res),
    ), patch(
        "backend.api.routes.campaigns.generate.save_campaign_run", AsyncMock()
    ), patch("backend.api.routes.campaigns.generate.record_campaign"), patch(
        "backend.api.routes.campaigns.generate.get_email_service",
        side_effect=Exception("Email init failed"),
    ):
        response = await async_client.post(
            "/api/v1/campaigns/generate",
            json={
                "city": "Mumbai",
                "festival": "Diwali",
                "business_type": "Jewelry",
                "budget": 1000,
                "languages": ["hi"],
                "channels": ["whatsapp"],
            },
        )
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_generate_campaign_overall_failure(async_client, mock_validators):
    # lines 329-330
    with patch(
        "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
        side_effect=Exception("Crashing"),
    ):
        response = await async_client.post(
            "/api/v1/campaigns/generate",
            json={
                "city": "Mumbai",
                "festival": "Diwali",
                "business_type": "Jewelry",
                "budget": 1000,
                "languages": ["hi"],
            },
        )
        assert response.status_code == 500
        # Check error response contains expected message
        response_data = response.json()
        assert "error" in response_data or "detail" in response_data
        error_text = str(response_data)
        assert (
            "Campaign generation failed" in error_text
            or "Crashing" in error_text
            or "error" in error_text.lower()
        )


@pytest.mark.asyncio
async def test_generate_campaign_stream_success(async_client, mock_validators):
    # lines 334-440
    mock_res = {"cultural_score": 0.8}
    with patch(
        "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
        AsyncMock(return_value=mock_res),
    ), patch(
        "backend.api.routes.campaigns.generate.save_campaign_run", AsyncMock()
    ), patch("backend.api.routes.campaigns.generate.record_campaign"), patch(
        "backend.api.routes.campaigns.generate.get_search_service"
    ):
        # Pre-populate some data so it doesn't block indefinitely
        await update_campaign_status("test_camp_123", "completed")

        response = await async_client.get(
            "/api/v1/campaigns/stream",
            params={
                "campaign_id": "test_camp_123",
                "city": "Mumbai",
                "festival": "Diwali",
                "business_type": "Jewelry",
                "budget": 50000,
                "languages": "hi",
            },
        )
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]
        # Check if "data:" is in the response text
        assert "data:" in response.text
        assert "event: done" in response.text


@pytest.mark.asyncio
async def test_fire_and_forget():
    # lines 36-43
    mock_coro = AsyncMock()
    with patch("asyncio.create_task") as mock_create:
        from backend.api.routes.campaigns.generate import fire_and_forget

        fire_and_forget(mock_coro())
        mock_create.assert_called()

    # Test error in fire_and_forget wrapper
    async def failing_coro():
        raise Exception("Async Failure")

    from backend.api.routes.campaigns.generate import fire_and_forget

    fire_and_forget(failing_coro())
    # Wait a bit to let any background tasks run (if they were real)
    await asyncio.sleep(0)

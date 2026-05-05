import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from apps.backend.api.clerk_auth import ClerkAuthMiddleware

# Store original ClerkAuthMiddleware.__call__ at module import time
_original_clerk_call = ClerkAuthMiddleware.__call__


@pytest.fixture(autouse=True)
def bypass_auth_middleware():
    """Bypass ClerkAuthMiddleware by patching its __call__ method."""

    async def bypass_call(self, scope, receive, send):
        """ASGI bypass that sets user_id in scope and calls app directly."""
        if scope["type"] == "http":
            if "state" not in scope:
                scope["state"] = {}
            scope["state"]["user_id"] = "user_123"
        return await self.app(scope, receive, send)

    ClerkAuthMiddleware.__call__ = bypass_call
    yield
    ClerkAuthMiddleware.__call__ = _original_clerk_call


@pytest.fixture
def mock_validators():
    """Mock campaign input validators (synchronous in 2026 update)."""
    with (
        patch("backend.api.routes.campaigns.generate.validate_city", return_value="mumbai"),
        patch("backend.api.routes.campaigns.generate.validate_festival", return_value="diwali"),
        patch(
            "backend.api.routes.campaigns.generate.validate_business_type",
            return_value="jewelry",
        ),
        patch(
            "backend.api.routes.campaigns.generate.validate_languages",
            return_value=["hi", "en"],
        ),
        patch(
            "backend.api.routes.campaigns.generate.validate_channels",
            return_value=["whatsapp", "sms"],
        ),
    ):
        yield


@pytest.mark.asyncio
async def test_generate_campaign_budget_error(client_with_mocks, mock_validators):
    # line 83
    response = await client_with_mocks.post(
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
    # FastAPI/Pydantic validation returns 422 for invalid data
    assert response.status_code == 422
    # FastAPI validation error - check for budget-related error
    response_text = response.text
    assert (
        "budget" in response_text.lower()
        or "greater than" in response_text.lower()
        or "422" in response_text
    )


@pytest.mark.asyncio
async def test_generate_campaign_success_parallel(client_with_mocks, mock_validators):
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

    with (
        patch(
            "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
            AsyncMock(return_value=mock_res),
        ),
        patch("backend.api.routes.campaigns.generate.record_campaign"),
        patch("backend.api.routes.campaigns.generate.save_campaign_run", AsyncMock()),
        patch("backend.api.routes.campaigns.generate.record_campaign_node"),
        patch("backend.api.routes.campaigns.generate.get_email_service"),
        patch("backend.api.routes.campaigns.generate.get_whatsapp_service"),
        patch("backend.api.routes.campaigns.generate.get_webhook_service"),
        patch("backend.api.routes.campaigns.generate.get_search_service"),
    ):
        response = await client_with_mocks.post(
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
async def test_generate_campaign_partial_failure(client_with_mocks, mock_validators):
    # lines 124-130
    def side_effect(language, **kwargs):
        if language == "hi":
            return {"cultural_score": 0.8}
        raise Exception("Generation Failed for EN")

    with (
        patch(
            "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
            side_effect=side_effect,
        ),
        patch("backend.api.routes.campaigns.generate.save_campaign_run", AsyncMock()),
        patch("backend.api.routes.campaigns.generate.record_campaign"),
    ):
        response = await client_with_mocks.post(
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
async def test_generate_campaign_persistence_error(client_with_mocks, mock_validators):
    # lines 194-195
    mock_res = {"cultural_score": 0.5}
    with (
        patch(
            "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
            AsyncMock(return_value=mock_res),
        ),
        patch(
            "backend.api.routes.campaigns.generate.save_campaign_run",
            AsyncMock(side_effect=Exception("DB Error")),
        ),
        patch("backend.api.routes.campaigns.generate.record_campaign"),
    ):
        # Should catch exception at 194-195 and still return 200 (resilient)
        response = await client_with_mocks.post(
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
async def test_generate_campaign_notification_error(client_with_mocks, mock_validators):
    # line 262-263
    mock_res = {"cultural_score": 0.9}
    with (
        patch(
            "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
            AsyncMock(return_value=mock_res),
        ),
        patch("backend.api.routes.campaigns.generate.save_campaign_run", AsyncMock()),
        patch("backend.api.routes.campaigns.generate.record_campaign"),
        patch(
            "backend.api.routes.campaigns.generate.get_email_service",
            side_effect=Exception("Email init failed"),
        ),
    ):
        response = await client_with_mocks.post(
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
async def test_generate_campaign_overall_failure(client_with_mocks, mock_validators):
    # lines 329-330
    with patch(
        "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
        side_effect=Exception("Crashing"),
    ):
        response = await client_with_mocks.post(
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
async def test_spawn_background_task():
    # lines 36-43
    mock_coro = AsyncMock()
    with patch("asyncio.create_task") as mock_create:
        from backend.api.routes.campaigns.generate import spawn_background_task

        spawn_background_task(mock_coro())
        mock_create.assert_called()

    # Test error in spawn_background_task wrapper
    async def failing_coro():
        raise Exception("Async Failure")

    from backend.api.routes.campaigns.generate import spawn_background_task

    spawn_background_task(failing_coro())
    # Wait a bit to let any background tasks run (if they were real)
    await asyncio.sleep(0)

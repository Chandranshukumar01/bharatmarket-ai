"""Unit tests for Campaign Generation API.

Standard: 2026 Industrial ASGI (Isolated Router Test)
"""
import pytest
import httpx
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi import FastAPI, HTTPException

import backend.api.routes.campaigns.generate as gen_module

@pytest.fixture
def test_app():
    """Create a minimal app with only campaign routes and standardized exception handlers."""
    from backend.api.main import http_exception_handler
    app = FastAPI()
    app.include_router(gen_module.router)
    app.state.engine = MagicMock()
    app.add_exception_handler(HTTPException, http_exception_handler)
    return app

@pytest.fixture
async def isolated_client(test_app):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=test_app), base_url="http://test") as client:
        yield client

@pytest.fixture
def valid_request():
    return {
        "city": "jaipur",
        "business_type": "jewelry",
        "festival": "diwali",
        "budget": 50000,
        "languages": ["hindi"],
        "channels": ["whatsapp", "sms"]
    }

@pytest.fixture
def mock_campaign_result():
    return {
        "campaign_plan": {
            "timeline": {"phase_1": "Awareness"},
            "budget_allocation": {"whatsapp": 20000}
        },
        "cultural_validation": {"score": 0.95, "checks": {"tone": True}},
        "compliance": {"dpdpa": "compliant"},
        "templates": {"whatsapp": {"hindi": "Diwali Offer!"}},
        "expected_roi": 2.5
    }

@pytest.mark.unit
@pytest.mark.asyncio
class TestCampaignGenerationIsolated:
    """Isolated tests for campaign generation logic."""

    async def test_generate_campaign_success(self, isolated_client, valid_request, mock_campaign_result):
        """Should succeed with isolated client and direct module patching."""
        mock_gen = AsyncMock(return_value=mock_campaign_result)
        
        with patch.object(gen_module, 'generate_campaign_with_langgraph', mock_gen), \
             patch.object(gen_module, 'record_campaign', AsyncMock()), \
             patch.object(gen_module, 'save_campaign_run', AsyncMock()), \
             patch.object(gen_module, 'record_campaign_node', AsyncMock()):
            
            response = await isolated_client.post("/generate", json=valid_request)
        
        assert response.status_code == 200
        data = response.json()
        assert data["expected_roi"]["predicted"] == 2.5

    async def test_generate_campaign_requires_consent(self, isolated_client, valid_request):
        """Should return 403 if consent is missing."""
        valid_request["user_id"] = "user_123"
        with patch.object(gen_module, 'get_consent_manager') as mock_cm:
            mock_consent = MagicMock()
            mock_consent.verify_consent = AsyncMock(return_value=False)
            mock_cm.return_value = mock_consent
            
            response = await isolated_client.post("/generate", json=valid_request)
            
        assert response.status_code == 403

    async def test_generate_campaign_total_failure_returns_500(self, isolated_client, valid_request):
        """If AI generation fails for all languages, route should return 500."""
        mock_gen = AsyncMock(side_effect=Exception("Total Failure"))
        
        with patch.object(gen_module, 'generate_campaign_with_langgraph', mock_gen):
            response = await isolated_client.post("/generate", json=valid_request)
            
        assert response.status_code == 500

@pytest.mark.unit
class TestBackgroundTasks:
    """Tests for spawn_background_task utility (formerly fire_and_forget)."""

    @pytest.mark.asyncio
    async def test_spawn_background_task_creation(self):
        """Should create tracked background task."""
        async def dummy():
            await asyncio.sleep(0.01)
        
        task = gen_module.spawn_background_task(dummy(), "test_task")
        assert isinstance(task, asyncio.Task)
        await task

    @pytest.mark.asyncio
    async def test_spawn_background_task_exception_handling(self):
        """Exceptions in background tasks should be logged but not crash the app."""
        async def failing():
            raise ValueError("Test Error")
        
        with patch.object(gen_module.logger, 'error') as mock_log:
            task = gen_module.spawn_background_task(failing(), "fail_task")
            await asyncio.wait([task])
            
            # Should have logged the failure via structured tracking
            mock_log.assert_called()

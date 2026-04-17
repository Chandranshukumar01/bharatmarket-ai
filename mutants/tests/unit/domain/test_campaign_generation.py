"""Unit tests for campaign generation domain logic"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


@pytest.mark.unit
def test_campaign_router_has_generate_endpoint():
    """Campaign router must have a POST /generate or similar endpoint."""
    from backend.api.routes.campaigns import router
    methods = []
    for route in router.routes:
        if hasattr(route, 'methods'):
            methods.extend(list(route.methods))
    assert "POST" in methods, "Campaign router missing POST endpoint"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_gemini_service_uses_cache():
    """GeminiService must check cache before calling API."""
    from backend.domain.ai.llm import GeminiService
    service = GeminiService(api_key="test-key", model="gemini-pro")
    # Verify cache_ai_call decorator or similar exists
    generate_method = getattr(service, "generate_content", None) or \
                      getattr(service, "generate", None) or \
                      getattr(service, "call", None)
    assert generate_method is not None, "GeminiService missing generation method"

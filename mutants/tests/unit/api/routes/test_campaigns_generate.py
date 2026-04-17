"""Tests for backend.api.routes.campaigns.generate module.

Tests for campaign generation endpoints including:
- POST /generate - Main campaign generation
- POST /generate/stream - Streaming campaign generation
"""
import pytest
from unittest.mock import MagicMock, AsyncMock, patch, ANY
from fastapi import HTTPException, Request
import uuid
import asyncio


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def valid_campaign_request():
    """Return a valid campaign generation request."""
    return {
        "city": "Jaipur",
        "festival": "Diwali",
        "business_type": "Retail",
        "budget": 50000,
        "languages": ["hindi", "english"],
        "channels": ["whatsapp", "sms"],
        "tone": "traditional"
    }


@pytest.fixture
def mock_campaign_result():
    """Return a mock campaign generation result."""
    return {
        "draft": {
            "whatsapp_text": "Celebrate Diwali with amazing offers!",
            "sms_text": "Diwali Sale: 50% off!"
        },
        "cultural_score": 0.92,
        "expected_roi": 2.5,
        "validation": {
            "checks": {"cultural_appropriateness": True, "language_quality": True},
            "warnings": []
        },
        "target_audience": "Families celebrating Diwali",
        "key_messaging": "Traditional values with modern offers",
        "timeline": {"start": "2024-10-20", "end": "2024-11-05"},
        "budget_allocation": {"digital": 0.6, "print": 0.4}
    }


@pytest.fixture
def mock_fastapi_request():
    """Create a mock FastAPI request with app.state."""
    request = MagicMock(spec=Request)
    request.app.state.engine = MagicMock()
    return request


# ============================================================================
# Tests for POST /generate endpoint
# ============================================================================

@pytest.mark.unit
@pytest.mark.asyncio
@patch("backend.api.routes.campaigns.generate.generate_campaign_with_langgraph")
@patch("backend.api.routes.campaigns.generate.validate_city")
@patch("backend.api.routes.campaigns.generate.validate_festival")
@patch("backend.api.routes.campaigns.generate.validate_business_type")
@patch("backend.api.routes.campaigns.generate.validate_languages")
@patch("backend.api.routes.campaigns.generate.validate_channels")
async def test_generate_campaign_success(
    mock_validate_channels, mock_validate_languages, mock_validate_business_type,
    mock_validate_festival, mock_validate_city, mock_generate,
    valid_campaign_request, mock_campaign_result, mock_fastapi_request
):
    """Test successful campaign generation."""
    from backend.api.routes.campaigns.generate import generate_campaign, CampaignGenerationRequest
    
    # Setup mocks
    mock_validate_city.return_value = "jaipur"
    mock_validate_festival.return_value = "diwali"
    mock_validate_business_type.return_value = "retail"
    mock_validate_languages.return_value = ["hindi", "english"]
    mock_validate_channels.return_value = ["whatsapp", "sms"]
    mock_generate.return_value = mock_campaign_result
    
    with patch("backend.api.routes.campaigns.generate.record_campaign") as mock_record, \
         patch("backend.api.routes.campaigns.generate.save_campaign_run") as mock_save, \
         patch("backend.api.routes.campaigns.generate.record_campaign_node") as mock_node, \
         patch("backend.api.routes.campaigns.generate.get_email_service") as mock_email, \
         patch("backend.api.routes.campaigns.generate.get_whatsapp_service") as mock_whatsapp, \
         patch("backend.api.routes.campaigns.generate.get_webhook_service") as mock_webhook, \
         patch("backend.api.routes.campaigns.generate.get_search_service") as mock_search:
        
        mock_record.return_value = AsyncMock()
        mock_save.return_value = AsyncMock()
        
        request = CampaignGenerationRequest(**valid_campaign_request)
        result = await generate_campaign(request, mock_fastapi_request)
        
        assert "campaign_plan" in result
        assert "templates" in result
        assert "cultural_validation" in result
        assert "expected_roi" in result
        assert result["cultural_validation"]["score"] == 0.92
        assert result["expected_roi"]["predicted"] == 2.5


@pytest.mark.unit
@pytest.mark.asyncio
@patch("backend.api.routes.campaigns.generate.validate_city")
async def test_generate_campaign_validation_error(mock_validate_city, mock_fastapi_request):
    """Test campaign generation handles validation errors."""
    from backend.api.routes.campaigns.generate import generate_campaign, CampaignGenerationRequest
    from backend.domain.validators import ValidationError
    
    mock_validate_city.side_effect = ValidationError("Invalid city: UnknownCity")
    
    request = CampaignGenerationRequest(
        city="UnknownCity",
        festival="Diwali",
        business_type="Retail",
        budget=50000,
        languages=["hindi"],
        channels=["whatsapp"]
    )
    
    with pytest.raises(HTTPException) as exc_info:
        await generate_campaign(request, mock_fastapi_request)
    
    assert exc_info.value.status_code == 422


@pytest.mark.unit
@pytest.mark.asyncio
@patch("backend.api.routes.campaigns.generate.generate_campaign_with_langgraph")
@patch("backend.api.routes.campaigns.generate.validate_city")
@patch("backend.api.routes.campaigns.generate.validate_festival")
@patch("backend.api.routes.campaigns.generate.validate_business_type")
@patch("backend.api.routes.campaigns.generate.validate_languages")
@patch("backend.api.routes.campaigns.generate.validate_channels")
async def test_generate_campaign_invalid_budget(
    mock_validate_channels, mock_validate_languages, mock_validate_business_type,
    mock_validate_festival, mock_validate_city, mock_generate,
    mock_fastapi_request
):
    """Test campaign generation with invalid budget - Pydantic validation catches this."""
    from backend.api.routes.campaigns.generate import CampaignGenerationRequest
    from pydantic import ValidationError
    
    # Pydantic validates budget before route handler is called
    with pytest.raises(ValidationError) as exc_info:
        request = CampaignGenerationRequest(
            city="Jaipur",
            festival="Diwali",
            business_type="Retail",
            budget=-1000,  # Invalid negative budget
            languages=["hindi"],
            channels=["whatsapp"]
        )
    
    assert "budget" in str(exc_info.value).lower()


@pytest.mark.unit
@pytest.mark.asyncio
@patch("backend.api.routes.campaigns.generate.generate_campaign_with_langgraph")
@patch("backend.api.routes.campaigns.generate.validate_city")
@patch("backend.api.routes.campaigns.generate.validate_festival")
@patch("backend.api.routes.campaigns.generate.validate_business_type")
@patch("backend.api.routes.campaigns.generate.validate_languages")
@patch("backend.api.routes.campaigns.generate.validate_channels")
async def test_generate_campaign_all_failures(
    mock_validate_channels, mock_validate_languages, mock_validate_business_type,
    mock_validate_festival, mock_validate_city, mock_generate,
    mock_fastapi_request
):
    """Test handling when all language generations fail."""
    from backend.api.routes.campaigns.generate import generate_campaign, CampaignGenerationRequest
    
    mock_validate_city.return_value = "jaipur"
    mock_validate_festival.return_value = "diwali"
    mock_validate_business_type.return_value = "retail"
    mock_validate_languages.return_value = ["hindi", "english"]
    mock_validate_channels.return_value = ["whatsapp"]
    
    # Simulate all generations failing
    mock_generate.return_value = None
    
    request = CampaignGenerationRequest(
        city="Jaipur",
        festival="Diwali",
        business_type="Retail",
        budget=50000,
        languages=["hindi", "english"],
        channels=["whatsapp"]
    )
    
    with pytest.raises(HTTPException) as exc_info:
        await generate_campaign(request, mock_fastapi_request)
    
    assert exc_info.value.status_code == 500
    assert "Failed to generate campaign" in exc_info.value.detail


@pytest.mark.unit
@pytest.mark.asyncio
@patch("backend.api.routes.campaigns.generate.generate_campaign_with_langgraph")
@patch("backend.api.routes.campaigns.generate.validate_city")
@patch("backend.api.routes.campaigns.generate.validate_festival")
@patch("backend.api.routes.campaigns.generate.validate_business_type")
@patch("backend.api.routes.campaigns.generate.validate_languages")
@patch("backend.api.routes.campaigns.generate.validate_channels")
async def test_generate_campaign_selects_best_result(
    mock_validate_channels, mock_validate_languages, mock_validate_business_type,
    mock_validate_festival, mock_validate_city, mock_generate,
    mock_fastapi_request
):
    """Test that best result by cultural score is selected."""
    from backend.api.routes.campaigns.generate import generate_campaign, CampaignGenerationRequest
    
    mock_validate_city.return_value = "jaipur"
    mock_validate_festival.return_value = "diwali"
    mock_validate_business_type.return_value = "retail"
    mock_validate_languages.return_value = ["hindi", "english"]
    mock_validate_channels.return_value = ["whatsapp"]
    
    # Different results for different languages
    results = {
        "hindi": {
            "draft": {"whatsapp_text": "Hindi version"},
            "cultural_score": 0.95,
            "expected_roi": 3.0,
            "validation": {"checks": {}, "warnings": []},
            "target_audience": "",
            "key_messaging": "",
            "timeline": {},
            "budget_allocation": {}
        },
        "english": {
            "draft": {"whatsapp_text": "English version"},
            "cultural_score": 0.80,
            "expected_roi": 2.0,
            "validation": {"checks": {}, "warnings": []},
            "target_audience": "",
            "key_messaging": "",
            "timeline": {},
            "budget_allocation": {}
        }
    }
    
    async def mock_gen(*, city, festival, business_type, budget, language, tone):
        return results.get(language)
    
    mock_generate.side_effect = mock_gen
    
    with patch("backend.api.routes.campaigns.generate.record_campaign"), \
         patch("backend.api.routes.campaigns.generate.save_campaign_run"), \
         patch("backend.api.routes.campaigns.generate.record_campaign_node"), \
         patch("backend.api.routes.campaigns.generate.get_email_service"), \
         patch("backend.api.routes.campaigns.generate.get_whatsapp_service"), \
         patch("backend.api.routes.campaigns.generate.get_webhook_service"), \
         patch("backend.api.routes.campaigns.generate.get_search_service"):
        
        request = CampaignGenerationRequest(
            city="Jaipur",
            festival="Diwali",
            business_type="Retail",
            budget=50000,
            languages=["hindi", "english"],
            channels=["whatsapp"]
        )
        
        result = await generate_campaign(request, mock_fastapi_request)
        
        # Should select hindi result (0.95 > 0.80)
        assert result["cultural_validation"]["score"] == 0.95


# ============================================================================
# Tests for fire_and_forget helper
# ============================================================================

@pytest.mark.unit
@pytest.mark.asyncio
async def test_fire_and_forget_executes_coro():
    """Test fire_and_forget schedules and executes coroutine."""
    from backend.api.routes.campaigns.generate import fire_and_forget
    
    executed = False
    
    async def test_coro():
        nonlocal executed
        executed = True
    
    fire_and_forget(test_coro())
    
    # Give it time to execute
    await asyncio.sleep(0.1)
    
    assert executed is True


@pytest.mark.unit
@pytest.mark.asyncio
async def test_fire_and_forget_logs_errors(caplog):
    """Test fire_and_forget logs errors from background tasks."""
    from backend.api.routes.campaigns.generate import fire_and_forget
    import logging
    
    async def failing_coro():
        raise ValueError("Background task failed")
    
    with caplog.at_level(logging.ERROR):
        fire_and_forget(failing_coro())
        await asyncio.sleep(0.1)
    
    assert "Background task failed silently" in caplog.text


# ============================================================================
# Tests for Pydantic models
# ============================================================================

@pytest.mark.unit
def test_campaign_generation_request_model():
    """Test CampaignGenerationRequest model."""
    from backend.api.routes.campaigns.generate import CampaignGenerationRequest
    
    request = CampaignGenerationRequest(
        city="Jaipur",
        festival="Diwali",
        business_type="Retail",
        budget=50000,
        languages=["hindi", "english"],
        channels=["whatsapp", "sms"],
        tone="traditional"
    )
    
    assert request.city == "Jaipur"
    assert request.festival == "Diwali"
    assert request.budget == 50000
    assert request.languages == ["hindi", "english"]
    assert request.channels == ["whatsapp", "sms"]
    assert request.tone == "traditional"


@pytest.mark.unit
def test_campaign_generation_request_minimal():
    """Test CampaignGenerationRequest with minimal fields."""
    from backend.api.routes.campaigns.generate import CampaignGenerationRequest
    
    # Test with only required fields (tone has default "balanced")
    request = CampaignGenerationRequest(
        city="Mumbai",
        festival="Holi",
        business_type="Jewelry",
        budget=10000,
        languages=["hindi"],
        channels=["sms"]
    )
    
    assert request.tone == "balanced"  # Default value


@pytest.mark.unit
def test_campaign_generation_response_model():
    """Test CampaignGenerationResponse model."""
    from backend.api.routes.campaigns.generate import CampaignGenerationResponse
    
    response = CampaignGenerationResponse(
        campaign_plan={
            "timeline": {},
            "budget_allocation": {}
        },
        templates={
            "whatsapp": {},
            "sms": {}
        },
        cultural_validation={
            "score": 0.92,
            "checks_passed": [],
            "warnings": [],
            "details": {}
        },
        expected_roi={
            "predicted": 2.5,
            "confidence": 0.0,
            "basis": "test"
        }
    )
    
    assert response.cultural_validation["score"] == 0.92
    assert response.expected_roi["predicted"] == 2.5

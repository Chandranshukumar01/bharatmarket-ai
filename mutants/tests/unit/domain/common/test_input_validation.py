"""Tests for input_validation.py (backend/domain/common/input_validation.py).

Input validation and sanitization tests.
"""
import pytest
from datetime import datetime

from backend.domain.common.input_validation import (
    ValidationError,
    SanitizedInput,
    CampaignGenerationInput,
)


@pytest.mark.unit
def test_validation_error_creation():
    """Test ValidationError exception."""
    error = ValidationError("Test validation error")
    assert str(error) == "Test validation error"


@pytest.mark.unit
def test_sanitized_input_creation():
    """Test SanitizedInput base model."""
    class TestInput(SanitizedInput):
        name: str
        
    # Test with null bytes and whitespace
    input_data = TestInput(name="  test\x00  ")
    assert input_data.name == "test"  # Sanitized


@pytest.mark.unit
def test_sanitized_input_strips_whitespace():
    """Test that SanitizedInput strips whitespace."""
    class TestInput(SanitizedInput):
        value: str
        
    data = TestInput(value="  hello world  ")
    assert data.value == "hello world"


@pytest.mark.unit
def test_campaign_generation_input_valid():
    """Test CampaignGenerationInput with valid data."""
    data = CampaignGenerationInput(
        city="mumbai",
        festival="diwali",
        business_type="jewelry",
        budget=50000.0
    )
    
    assert data.city == "mumbai"
    assert data.festival == "diwali"
    assert data.business_type == "jewelry"
    assert data.budget == 50000.0
    assert data.language == "hindi"  # Default
    assert data.tone == "balanced"  # Default


@pytest.mark.unit
def test_campaign_generation_input_city_normalization():
    """Test city name is normalized to lowercase."""
    data = CampaignGenerationInput(
        city="MUMBAI",
        festival="diwali",
        business_type="jewelry",
        budget=50000.0
    )
    
    assert data.city == "mumbai"


@pytest.mark.unit
def test_campaign_generation_input_city_strips_whitespace():
    """Test city name has whitespace stripped."""
    data = CampaignGenerationInput(
        city="  mumbai  ",
        festival="diwali",
        business_type="jewelry",
        budget=50000.0
    )
    
    assert data.city == "mumbai"


@pytest.mark.unit
def test_campaign_generation_input_invalid_city_characters():
    """Test city with invalid characters raises error."""
    with pytest.raises(ValueError) as exc_info:
        CampaignGenerationInput(
            city="mumbai<script>",
            festival="diwali",
            business_type="jewelry",
            budget=50000.0
        )
    
    assert "invalid characters" in str(exc_info.value).lower()


@pytest.mark.unit
def test_campaign_generation_input_empty_city():
    """Test empty city raises error."""
    with pytest.raises(ValueError) as exc_info:
        CampaignGenerationInput(
            city="",
            festival="diwali",
            business_type="jewelry",
            budget=50000.0
        )
    
    assert "cannot be empty" in str(exc_info.value).lower()


@pytest.mark.unit
def test_campaign_generation_input_festival_normalization():
    """Test festival name is normalized."""
    data = CampaignGenerationInput(
        city="delhi",
        festival="HOLI",
        business_type="retail",
        budget=30000.0
    )
    
    assert data.festival == "holi"


@pytest.mark.unit
def test_campaign_generation_input_invalid_festival():
    """Test festival with invalid characters raises error."""
    with pytest.raises(ValueError) as exc_info:
        CampaignGenerationInput(
            city="mumbai",
            festival="diwali festival",  # Space not allowed
            business_type="jewelry",
            budget=50000.0
        )
    
    assert "invalid characters" in str(exc_info.value).lower()


@pytest.mark.unit
def test_campaign_generation_input_custom_values():
    """Test CampaignGenerationInput with custom optional values."""
    data = CampaignGenerationInput(
        city="jaipur",
        festival="diwali",
        business_type="textiles",
        budget=75000.0,
        language="english",
        tone="formal",
        optimize_revenue=True
    )
    
    assert data.language == "english"
    assert data.tone == "formal"
    assert data.optimize_revenue is True

"""Tests for Domain Validators (backend/domain/validators.py).

Tests for input validation utilities.
"""

import pytest
from apps.backend.domain.validators import (
    normalize_key,
    normalize_festival_key,
    ValidationError,
    validate_city,
    validate_festival,
    validate_business_type,
    validate_languages,
    validate_channels,
)


class TestNormalizeKey:
    """Test normalize_key function."""

    def test_normalize_basic(self):
        """Test basic key normalization."""
        assert normalize_key("Mumbai") == "mumbai"
        assert normalize_key("  Delhi  ") == "delhi"
        assert normalize_key("Jaipur") == "jaipur"

    def test_normalize_empty(self):
        """Test normalizing empty string."""
        assert normalize_key("") == ""

    def test_normalize_none(self):
        """Test normalizing None."""
        assert normalize_key(None) == ""


class TestNormalizeFestivalKey:
    """Test normalize_festival_key function."""

    def test_normalize_festival_basic(self):
        """Test basic festival normalization."""
        assert normalize_festival_key("Diwali") == "diwali"
        assert normalize_festival_key("Holi") == "holi"

    def test_normalize_festival_strips_year(self):
        """Test stripping year suffix from festival."""
        assert normalize_festival_key("Diwali_2024") == "diwali"
        assert normalize_festival_key("Holi_2023") == "holi"


class TestValidationError:
    """Test ValidationError exception."""

    def test_validation_error_is_exception(self):
        """Test ValidationError is a ValueError subclass."""
        err = ValidationError("test error")
        assert isinstance(err, ValueError)
        assert str(err) == "test error"


class TestValidateCity:
    """Test validate_city function."""

    def test_validate_city_with_whitespace(self):
        """Test city validation strips whitespace."""
        result = validate_city("  Mumbai  ", allowed_cities={"mumbai"})
        assert result == "mumbai"

    def test_validate_city_raises_on_invalid(self):
        """Test invalid city raises ValidationError."""
        with pytest.raises(ValidationError):
            validate_city("invalid_city", allowed_cities={"mumbai"})


class TestValidateFestival:
    """Test validate_festival function."""

    def test_validate_festival_success(self):
        """Test validating valid festivals."""
        result = validate_festival("diwali", allowed_festivals={"diwali", "holi"})
        assert result == "diwali"

    def test_validate_festival_strips_year(self):
        """Test festival validation strips year suffix."""
        result = validate_festival("Diwali_2024", allowed_festivals={"diwali"})
        assert result == "diwali"

    def test_validate_festival_raises_on_invalid(self):
        """Test invalid festival raises ValidationError."""
        with pytest.raises(ValidationError):
            validate_festival("invalid_festival", allowed_festivals={"diwali"})


class TestValidateBusinessType:
    """Test validate_business_type function."""

    def test_validate_business_type_success(self):
        """Test validating valid business types."""
        result = validate_business_type(
            "retail", allowed_types={"retail", "restaurant"}
        )
        assert result == "retail"

    def test_validate_business_type_raises_on_invalid(self):
        """Test invalid business type raises ValidationError."""
        with pytest.raises(ValidationError):
            validate_business_type("invalid", allowed_types={"retail"})


class TestValidateLanguages:
    """Test validate_languages function."""

    def test_validate_languages_success(self):
        """Test validating languages."""
        result = validate_languages(
            ["hindi", "english"], allowed_languages={"hindi", "english", "marathi"}
        )
        assert result == ["hindi", "english"]

    def test_validate_languages_defaults_to_hindi(self):
        """Test empty languages defaults to hindi."""
        result = validate_languages([], allowed_languages={"hindi", "english"})
        assert result == ["hindi"]

    def test_validate_languages_removes_duplicates(self):
        """Test duplicate languages are removed."""
        result = validate_languages(
            ["hindi", "Hindi", "english"], allowed_languages={"hindi", "english"}
        )
        assert result == ["hindi", "english"]

    def test_validate_languages_raises_on_invalid(self):
        """Test invalid language raises ValidationError."""
        with pytest.raises(ValidationError):
            validate_languages(["invalid_lang"], allowed_languages={"hindi"})


class TestValidateChannels:
    """Test validate_channels function."""

    def test_validate_channels_success(self):
        """Test validating channels."""
        result = validate_channels(
            ["whatsapp", "sms"], allowed_channels={"whatsapp", "sms"}
        )
        assert result == ["whatsapp", "sms"]

    def test_validate_channels_defaults_to_whatsapp(self):
        """Test empty channels defaults to whatsapp."""
        result = validate_channels([], allowed_channels={"whatsapp", "sms"})
        assert result == ["whatsapp"]

    def test_validate_channels_raises_on_invalid(self):
        """Test invalid channel raises ValidationError."""
        with pytest.raises(ValidationError):
            validate_channels(["invalid_channel"], allowed_channels={"whatsapp"})

"""Tests for Validators API routes (backend/api/routes/validators.py).

Tests for input validation functions for cities, festivals, business types,
languages, and channels.
"""
import pytest
from unittest.mock import patch, MagicMock
from fastapi import HTTPException

import backend.api.routes.validators as validators_module
from backend.api.routes.validators import (
    normalize_key,
    validate_city,
    validate_business_type,
    normalize_festival_key,
    validate_festival,
    validate_languages,
    validate_channels,
    _ALLOWED_BUSINESS_TYPES,
    _ALLOWED_LANGUAGES,
    _ALLOWED_CHANNELS,
)


class TestNormalizeKey:
    """Test normalize_key function."""
    
    def test_normalize_lowercase(self):
        """Test normalizing to lowercase."""
        assert normalize_key("Mumbai") == "mumbai"
        assert normalize_key("Diwali") == "diwali"
    
    def test_normalize_strip_whitespace(self):
        """Test stripping whitespace."""
        assert normalize_key("  Mumbai  ") == "mumbai"
        assert normalize_key("Diwali   ") == "diwali"
    
    def test_normalize_empty_string(self):
        """Test normalizing empty string."""
        assert normalize_key("") == ""
    
    def test_normalize_none(self):
        """Test normalizing None."""
        assert normalize_key(None) == ""


class TestValidateCity:
    """Test validate_city function."""
    
    @patch('backend.api.routes.validators.load_cities')
    def test_validate_city_success(self, mock_load_cities):
        """Test validating a valid city."""
        mock_load_cities.return_value = {"mumbai": {}, "delhi": {}, "jaipur": {}}
        
        result = validate_city("Mumbai")
        assert result == "mumbai"
    
    @patch('backend.api.routes.validators.load_cities')
    def test_validate_city_with_whitespace(self, mock_load_cities):
        """Test validating city with whitespace."""
        mock_load_cities.return_value = {"mumbai": {}}
        
        result = validate_city("  Mumbai  ")
        assert result == "mumbai"
    
    @patch('backend.api.routes.validators.load_cities')
    def test_validate_city_invalid(self, mock_load_cities):
        """Test validating invalid city raises exception."""
        mock_load_cities.return_value = {"mumbai": {}, "delhi": {}}
        
        with pytest.raises(HTTPException) as exc_info:
            validate_city("InvalidCity")
        
        assert exc_info.value.status_code == 400
        assert "Unsupported city" in exc_info.value.detail
    
    @patch('backend.api.routes.validators.load_cities')
    def test_validate_city_empty(self, mock_load_cities):
        """Test validating empty city raises exception."""
        mock_load_cities.return_value = {"mumbai": {}}
        
        with pytest.raises(HTTPException) as exc_info:
            validate_city("")
        
        assert exc_info.value.status_code == 400


class TestValidateBusinessType:
    """Test validate_business_type function."""
    
    def test_validate_business_type_success(self):
        """Test validating allowed business type."""
        with patch.object(validators_module, '_ALLOWED_BUSINESS_TYPES', {"restaurant", "retail", "hotel"}):
            result = validate_business_type("Restaurant")
            assert result == "restaurant"
    
    def test_validate_business_type_invalid(self):
        """Test validating invalid business type."""
        with patch.object(validators_module, '_ALLOWED_BUSINESS_TYPES', {"restaurant", "retail"}):
            with pytest.raises(HTTPException) as exc_info:
                validate_business_type("InvalidBusiness")
            
            assert exc_info.value.status_code == 400
            assert "Unsupported business type" in exc_info.value.detail
    
    def test_validate_business_type_empty(self):
        """Test validating empty business type."""
        with patch.object(validators_module, '_ALLOWED_BUSINESS_TYPES', {"restaurant"}):
            with pytest.raises(HTTPException) as exc_info:
                validate_business_type("")
            
            assert exc_info.value.status_code == 400


class TestNormalizeFestivalKey:
    """Test normalize_festival_key function."""
    
    def test_normalize_festival_basic(self):
        """Test normalizing festival name."""
        assert normalize_festival_key("Diwali") == "diwali"
        assert normalize_festival_key("Holi") == "holi"
    
    def test_normalize_festival_strips_year_suffix(self):
        """Test stripping year suffix."""
        assert normalize_festival_key("Diwali_2024") == "diwali"
        assert normalize_festival_key("Holi_2023") == "holi"
        assert normalize_festival_key("Christmas_2025") == "christmas"
    
    def test_normalize_festival_whitespace(self):
        """Test normalizing festival with whitespace."""
        assert normalize_festival_key("  Diwali  ") == "diwali"


class TestValidateFestival:
    """Test validate_festival function."""
    
    @patch('backend.api.routes.validators.load_festivals')
    def test_validate_festival_success(self, mock_load_festivals):
        """Test validating a valid festival."""
        mock_load_festivals.return_value = {"diwali": {}, "holi": {}, "eid": {}}
        
        result = validate_festival("Diwali")
        assert result == "diwali"
    
    @patch('backend.api.routes.validators.load_festivals')
    def test_validate_festival_with_year_suffix(self, mock_load_festivals):
        """Test validating festival with year suffix stripped."""
        mock_load_festivals.return_value = {"diwali": {}}
        
        result = validate_festival("Diwali_2024")
        assert result == "diwali"
    
    @patch('backend.api.routes.validators.load_festivals')
    def test_validate_festival_invalid(self, mock_load_festivals):
        """Test validating invalid festival."""
        mock_load_festivals.return_value = {"diwali": {}, "holi": {}}
        
        with pytest.raises(HTTPException) as exc_info:
            validate_festival("InvalidFestival")
        
        assert exc_info.value.status_code == 400
        assert "Unsupported festival" in exc_info.value.detail


class TestValidateLanguages:
    """Test validate_languages function."""
    
    def test_validate_languages_success(self):
        """Test validating allowed languages."""
        with patch.object(validators_module, '_ALLOWED_LANGUAGES', {"hindi", "english", "marathi", "gujarati"}):
            result = validate_languages(["Hindi", "English"])
            assert result == ["hindi", "english"]
    
    def test_validate_languages_normalizes_case(self):
        """Test language case normalization."""
        with patch.object(validators_module, '_ALLOWED_LANGUAGES', {"hindi", "english"}):
            result = validate_languages(["HINDI", "EnGlIsH"])
            assert result == ["hindi", "english"]
    
    def test_validate_languages_removes_duplicates(self):
        """Test duplicate removal while preserving order."""
        with patch.object(validators_module, '_ALLOWED_LANGUAGES', {"hindi", "english"}):
            result = validate_languages(["hindi", "english", "Hindi", "English"])
            assert result == ["hindi", "english"]
    
    def test_validate_languages_defaults_to_hindi(self):
        """Test defaulting to Hindi when empty."""
        with patch.object(validators_module, '_ALLOWED_LANGUAGES', {"hindi", "english"}):
            result = validate_languages([])
            assert result == ["hindi"]
    
    def test_validate_languages_defaults_to_hindi_with_none(self):
        """Test defaulting to Hindi when None."""
        with patch.object(validators_module, '_ALLOWED_LANGUAGES', {"hindi", "english"}):
            result = validate_languages(None)
            assert result == ["hindi"]
    
    def test_validate_languages_invalid_language(self):
        """Test invalid language raises exception."""
        with patch.object(validators_module, '_ALLOWED_LANGUAGES', {"hindi", "english"}):
            with pytest.raises(HTTPException) as exc_info:
                validate_languages(["InvalidLanguage"])
            
            assert exc_info.value.status_code == 400
            assert "Unsupported language" in exc_info.value.detail


class TestValidateChannels:
    """Test validate_channels function."""
    
    def test_validate_channels_success(self):
        """Test validating allowed channels."""
        result = validate_channels(["WhatsApp", "SMS"])
        assert result == ["whatsapp", "sms"]
    
    def test_validate_channels_normalizes_case(self):
        """Test channel case normalization."""
        result = validate_channels(["WHATSAPP", "Sms"])
        assert result == ["whatsapp", "sms"]
    
    def test_validate_channels_removes_duplicates(self):
        """Test duplicate removal while preserving order."""
        result = validate_channels(["whatsapp", "sms", "WhatsApp", "SMS"])
        assert result == ["whatsapp", "sms"]
    
    def test_validate_channels_defaults_to_whatsapp(self):
        """Test defaulting to WhatsApp when empty."""
        result = validate_channels([])
        assert result == ["whatsapp"]
    
    def test_validate_channels_defaults_to_whatsapp_with_none(self):
        """Test defaulting to WhatsApp when None."""
        result = validate_channels(None)
        assert result == ["whatsapp"]
    
    def test_validate_channels_invalid_channel(self):
        """Test invalid channel raises exception."""
        with pytest.raises(HTTPException) as exc_info:
            validate_channels(["InvalidChannel"])
        
        assert exc_info.value.status_code == 400
        assert "Unsupported channel" in exc_info.value.detail
    
    def test_validate_channels_filters_empty_strings(self):
        """Test that empty strings are filtered out."""
        result = validate_channels(["", "whatsapp", "", "sms"])
        assert result == ["whatsapp", "sms"]


class TestConstants:
    """Test module constants."""
    
    def test_allowed_channels(self):
        """Test allowed channels constant."""
        assert "whatsapp" in _ALLOWED_CHANNELS
        assert "sms" in _ALLOWED_CHANNELS
    
    def test_allowed_languages_contains_english(self):
        """Test that English is always in allowed languages."""
        assert "english" in _ALLOWED_LANGUAGES

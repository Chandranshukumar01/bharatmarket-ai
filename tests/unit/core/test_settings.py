"""Tests for Settings (backend/core/config/settings.py).

Tests for application settings and configuration.
"""
import pytest
from unittest.mock import patch, MagicMock
import os

from backend.core.config.settings import (
    Settings,
    get_settings,
)


class TestSettings:
    """Test Settings class."""
    
    def test_settings_has_required_attributes(self):
        """Test that Settings has required configuration attributes."""
        settings = Settings()
        
        # Check essential attributes exist
        assert hasattr(settings, 'app_name')
        assert hasattr(settings, 'app_version')
        assert hasattr(settings, 'debug')
        assert hasattr(settings, 'app_env')
    
    def test_settings_default_values(self):
        """Test Settings default values."""
        settings = Settings()
        
        assert settings.app_name == "BharatMarket AI"
    
    @patch.dict(os.environ, {'APP_ENV': 'testing'}, clear=False)
    def test_settings_from_environment(self):
        """Test Settings reads from environment."""
        settings = Settings()
        
        assert settings.app_env == 'testing'


class TestGetSettings:
    """Test get_settings function."""
    
    def test_get_settings_returns_settings(self):
        """Test get_settings returns Settings instance."""
        settings = get_settings()
        
        assert isinstance(settings, Settings)
    
    def test_get_settings_caches_result(self):
        """Test get_settings caches the result."""
        settings1 = get_settings()
        settings2 = get_settings()
        
        assert settings1 is settings2


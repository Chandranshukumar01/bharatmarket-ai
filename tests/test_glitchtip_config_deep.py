"""Deep behavioral tests for GlitchTip Config Service.

Coverage Goal: 90%+ for glitchtip_config.py
"""

import pytest
from unittest.mock import patch, MagicMock

from backend.services.glitchtip_config import (
    GlitchTipConfig,
    init_glitchtip,
    init_error_tracking,
)


# =============================================================================
# Test GlitchTipConfig
# =============================================================================

def test_get_dsn_glitchtip_env():
    """Test get_dsn returns GLITCHTIP_DSN (Lines 21-23)."""
    with patch.dict("os.environ", {"GLITCHTIP_DSN": "https://glitchtip.example.com/1"}, clear=True):
        result = GlitchTipConfig.get_dsn()
        
        assert result == "https://glitchtip.example.com/1"


def test_get_dsn_sentry_fallback():
    """Test get_dsn falls back to SENTRY_DSN (Lines 23)."""
    with patch.dict("os.environ", {"SENTRY_DSN": "https://sentry.example.com/1"}, clear=True):
        result = GlitchTipConfig.get_dsn()
        
        assert result == "https://sentry.example.com/1"


def test_get_dsn_glitchtip_priority():
    """Test GLITCHTIP_DSN takes priority over SENTRY_DSN."""
    with patch.dict("os.environ", {
        "GLITCHTIP_DSN": "https://glitchtip.example.com/1",
        "SENTRY_DSN": "https://sentry.example.com/1"
    }, clear=True):
        result = GlitchTipConfig.get_dsn()
        
        assert result == "https://glitchtip.example.com/1"


def test_get_dsn_not_configured():
    """Test get_dsn returns None when not configured."""
    with patch.dict("os.environ", {}, clear=True):
        result = GlitchTipConfig.get_dsn()
        
        assert result is None


def test_is_configured_true():
    """Test is_configured returns True when DSN set (Lines 26-28)."""
    with patch.object(GlitchTipConfig, "get_dsn", return_value="https://example.com/1"):
        result = GlitchTipConfig.is_configured()
        
        assert result is True


def test_is_configured_false():
    """Test is_configured returns False when DSN not set."""
    with patch.object(GlitchTipConfig, "get_dsn", return_value=None):
        result = GlitchTipConfig.is_configured()
        
        assert result is False


def test_get_sdk_config_no_dsn():
    """Test get_sdk_config returns empty dict when no DSN (Lines 34-35)."""
    with patch.object(GlitchTipConfig, "get_dsn", return_value=None):
        result = GlitchTipConfig.get_sdk_config()
        
        assert result == {}


def test_get_sdk_config_defaults():
    """Test get_sdk_config with default values (Lines 37-43)."""
    with patch.object(GlitchTipConfig, "get_dsn", return_value="https://example.com/1"):
        with patch.dict("os.environ", {}, clear=True):
            result = GlitchTipConfig.get_sdk_config()
            
            assert result["dsn"] == "https://example.com/1"
            assert result["traces_sample_rate"] == 0.1
            assert result["profiles_sample_rate"] == 0.1
            assert result["environment"] == "development"
            assert result["release"] == "0.1.0"


def test_get_sdk_config_custom_values():
    """Test get_sdk_config with custom environment values (Lines 39-42)."""
    with patch.object(GlitchTipConfig, "get_dsn", return_value="https://example.com/1"):
        with patch.dict("os.environ", {
            "GLITCHTIP_TRACES_SAMPLE_RATE": "0.5",
            "GLITCHTIP_PROFILES_SAMPLE_RATE": "0.3",
            "APP_ENV": "production",
            "VERSION": "1.2.3"
        }, clear=True):
            result = GlitchTipConfig.get_sdk_config()
            
            assert result["traces_sample_rate"] == 0.5
            assert result["profiles_sample_rate"] == 0.3
            assert result["environment"] == "production"
            assert result["release"] == "1.2.3"


# =============================================================================
# Test init_glitchtip
# =============================================================================

def test_init_glitchtip_not_configured():
    """Test init_glitchtip returns None when not configured (Lines 52-54)."""
    with patch.object(GlitchTipConfig, "get_sdk_config", return_value={}):
        result = init_glitchtip()
        
        assert result is None


@patch("sentry_sdk.init")
@patch("sentry_sdk.integrations.fastapi.FastApiIntegration")
@patch("sentry_sdk.integrations.starlette.StarletteIntegration")
def test_init_glitchtip_success(mock_starlette, mock_fastapi, mock_init):
    """Test init_glitchtip initializes SDK (Lines 56-68)."""
    with patch.object(GlitchTipConfig, "get_sdk_config", return_value={
        "dsn": "https://example.com/1",
        "traces_sample_rate": 0.1,
        "profiles_sample_rate": 0.1,
        "environment": "test",
        "release": "1.0.0"
    }):
        result = init_glitchtip()
        
        assert result is not None
        mock_init.assert_called_once()


def test_init_glitchtip_import_error():
    """Test init_glitchtip handles import error."""
    with patch.object(GlitchTipConfig, "get_sdk_config", return_value={
        "dsn": "https://example.com/1",
        "traces_sample_rate": 0.1,
        "profiles_sample_rate": 0.1,
        "environment": "test",
        "release": "1.0.0"
    }):
        # Simulate sentry_sdk not being installed
        import sys
        original_modules = sys.modules.copy()
        
        def mock_import(name, *args, **kwargs):
            if name in ["sentry_sdk", "sentry_sdk.integrations.fastapi", "sentry_sdk.integrations.starlette"]:
                raise ImportError(f"No module named '{name}'")
            return original_modules.get(name) or MagicMock()
        
        with patch("builtins.__import__", side_effect=mock_import):
            with pytest.raises(ImportError):
                init_glitchtip()


# =============================================================================
# Test Backward Compatibility
# =============================================================================

def test_init_error_tracking_alias():
    """Test init_error_tracking is alias for init_glitchtip (Line 72)."""
    assert init_error_tracking is init_glitchtip

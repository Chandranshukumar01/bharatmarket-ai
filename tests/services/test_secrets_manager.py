"""Unit tests for Secrets Manager."""

import pytest
import os
import httpx
from unittest.mock import patch, MagicMock, AsyncMock
from apps.backend.services.secrets_manager import SecretsManager, secrets_manager

@pytest.mark.asyncio
async def test_fetch_secrets_no_token():
    """Test fallback to environment when DOPPLER_TOKEN is missing."""
    with patch("os.getenv") as mock_env:
        def side_effect(key, default=None):
            if key == "DOPPLER_TOKEN": return None
            if key == "DATABASE_URL": return "sqlite:///test.db"
            return default
        mock_env.side_effect = side_effect
        
        sm = SecretsManager()
        secrets = await sm.fetch_secrets()
        
        assert "DATABASE_URL" in secrets
        assert secrets["DATABASE_URL"] == "sqlite:///test.db"
        # Cache is correctly populated from env when Doppler unavailable
        assert sm._secrets_cache == {"DATABASE_URL": "sqlite:///test.db"}

@pytest.mark.asyncio
async def test_fetch_secrets_with_token():
    """Test fetching from Doppler API."""
    mock_response_data = {
        "DATABASE_URL": {"raw": "postgresql://prod"},
        "API_KEY": {"raw": "secret-123"}
    }
    
    with patch("os.getenv") as mock_env:
        def side_effect(key, default=None):
            if key == "DOPPLER_TOKEN": return "mock-token"
            return default
        mock_env.side_effect = side_effect
        
        sm = SecretsManager()
        
        with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
            mock_resp = MagicMock()
            mock_resp.json.return_value = mock_response_data
            mock_resp.raise_for_status = MagicMock()
            mock_get.return_value = mock_resp
            
            secrets = await sm.fetch_secrets()
            
            assert secrets["DATABASE_URL"] == "postgresql://prod"
            assert secrets["API_KEY"] == "secret-123"
            assert sm._secrets_cache == secrets
            mock_get.assert_called_once()
            # Verify headers and params
            args, kwargs = mock_get.call_args
            assert kwargs["headers"]["Authorization"] == "Bearer mock-token"
            assert kwargs["params"]["project"] == "bharatmarket-ai"


def test_get_secret():
    """Test retrieval from cache and env fallback."""
    from datetime import datetime, timezone
    sm = SecretsManager()
    sm._secrets_cache = {"CACHED": "val1"}
    sm._cache_loaded_at = datetime.now(timezone.utc)  # Make cache fresh
    
    with patch("os.getenv") as mock_env:
        mock_env.return_value = "env_val"
        
        # 1. From cache (cache is fresh, should return cached value)
        assert sm.get_secret("CACHED") == "val1"
        
        # 2. From env fallback (not in cache)
        assert sm.get_secret("NOT_CACHED") == "env_val"
        mock_env.assert_called_with("NOT_CACHED")

def test_load_from_env():
    """Test loading batch of required secrets from environment."""
    sm = SecretsManager()
    with patch("os.getenv") as mock_env:
        mock_env.side_effect = lambda k: f"val_{k}"
        secrets = sm._load_from_env()
        
        assert secrets["DATABASE_URL"] == "val_DATABASE_URL"
        assert secrets["REDIS_URL"] == "val_REDIS_URL"
        assert secrets["GOOGLE_API_KEY"] == "val_GOOGLE_API_KEY"

def test_singleton_instance():
    """Verify global instance."""
    assert isinstance(secrets_manager, SecretsManager)

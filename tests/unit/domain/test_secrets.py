"""
Unit Tests: Secrets Manager - Doppler Integration with Caching

Behavior-validating tests for secrets fetching and caching.
Expected coverage: 85-95%

BEHAVIORS COVERED:
- secrets/fetch_from_doppler_api
- secrets/fallback_to_env_when_no_token
- secrets/cache_with_ttl
- secrets/cache_refresh_when_stale
- secrets/get_secret_from_cache_or_env
- secrets/load_required_from_env_fallback
- secrets/cache_freshness_check

STATUS: Active source of truth for secrets testing
"""

import pytest
import os
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock, patch, AsyncMock

from apps.backend.infrastructure.privacy.secrets import SecretsManager


class TestSecretsManagerInit:
    """
    TEST ID: SEC_001-004
    BEHAVIOR: Initialization with configuration
    """

    def test_init_reads_env_vars(self):
        """
        BEHAVIOR_ID: SEC_032
        BEHAVIOR: BEHAVIOR_ID: SEC_001
        """
        with patch.dict(os.environ, {"DOPPLER_TOKEN": "test-token"}):
            manager = SecretsManager()
            assert manager.doppler_token == "test-token"

    def test_init_defaults(self):
        """
        BEHAVIOR_ID: SEC_033
        BEHAVIOR: BEHAVIOR_ID: SEC_002
        """
        # Clear relevant env vars
        with patch.dict(os.environ, {}, clear=True):
            manager = SecretsManager()

            assert manager.doppler_token is None
            assert manager.project == "bharatmarket-ai"
            assert manager.config == "prd"
            assert manager._cache_ttl_seconds == 300

    def test_init_custom_values(self):
        """
        BEHAVIOR_ID: SEC_034
        BEHAVIOR: BEHAVIOR_ID: SEC_003
        """
        env = {
            "DOPPLER_TOKEN": "custom-token",
            "DOPPLER_PROJECT": "my-project",
            "DOPPLER_CONFIG": "dev",
            "SECRETS_CACHE_TTL_SECONDS": "600",
        }

        with patch.dict(os.environ, env):
            manager = SecretsManager()

            assert manager.doppler_token == "custom-token"
            assert manager.project == "my-project"
            assert manager.config == "dev"
            assert manager._cache_ttl_seconds == 600

    def test_init_empty_cache(self):
        """
        BEHAVIOR_ID: SEC_035
        BEHAVIOR: BEHAVIOR_ID: SEC_004
        """
        manager = SecretsManager()

        assert manager._secrets_cache == {}
        assert manager._cache_loaded_at is None


class TestIsCacheFresh:
    """
    TEST ID: SEC_005-009
    BEHAVIOR: Cache freshness checking
    """

    def test_cache_fresh_when_recent(self):
        """
        BEHAVIOR_ID: SEC_036
        BEHAVIOR: BEHAVIOR_ID: SEC_005
        """
        manager = SecretsManager()
        manager._secrets_cache = {"KEY": "value"}
        manager._cache_loaded_at = datetime.now(timezone.utc)
        manager._cache_ttl_seconds = 300

        assert manager._is_cache_fresh() is True

    def test_cache_stale_after_ttl(self):
        """
        BEHAVIOR_ID: SEC_037
        BEHAVIOR: BEHAVIOR_ID: SEC_006
        """
        manager = SecretsManager()
        manager._secrets_cache = {"KEY": "value"}
        manager._cache_loaded_at = datetime.now(timezone.utc) - timedelta(seconds=400)
        manager._cache_ttl_seconds = 300

        assert manager._is_cache_fresh() is False

    def test_cache_not_fresh_when_empty(self):
        """
        BEHAVIOR_ID: SEC_038
        BEHAVIOR: BEHAVIOR_ID: SEC_007
        """
        manager = SecretsManager()
        manager._secrets_cache = {}
        manager._cache_loaded_at = datetime.now(timezone.utc)

        assert manager._is_cache_fresh() is False

    def test_cache_not_fresh_when_never_loaded(self):
        """
        BEHAVIOR_ID: SEC_039
        BEHAVIOR: BEHAVIOR_ID: SEC_008
        """
        manager = SecretsManager()
        manager._secrets_cache = {"KEY": "value"}
        manager._cache_loaded_at = None

        assert manager._is_cache_fresh() is False

    def test_cache_boundary_exact_ttl(self):
        """
        BEHAVIOR_ID: SEC_040
        BEHAVIOR: BEHAVIOR_ID: SEC_009
        """
        manager = SecretsManager()
        manager._secrets_cache = {"KEY": "value"}
        manager._cache_loaded_at = datetime.now(timezone.utc) - timedelta(seconds=300)
        manager._cache_ttl_seconds = 300

        # Cache loaded exactly TTL seconds ago is stale (< comparison)
        assert manager._is_cache_fresh() is False


class TestLoadFromEnv:
    """
    TEST ID: SEC_010-013
    BEHAVIOR: Environment variable fallback
    """

    def test_load_from_env_returns_dict(self):
        """
        BEHAVIOR_ID: SEC_041
        BEHAVIOR: BEHAVIOR_ID: SEC_010
        """
        env = {
            "DATABASE_URL": "postgres://localhost/db",
            "REDIS_URL": "redis://localhost:6379",
        }

        with patch.dict(os.environ, env):
            manager = SecretsManager()
            result = manager._load_from_env()

            assert isinstance(result, dict)
            assert result["DATABASE_URL"] == "postgres://localhost/db"
            assert result["REDIS_URL"] == "redis://localhost:6379"

    def test_load_from_env_missing_vars(self):
        """
        BEHAVIOR_ID: SEC_042
        BEHAVIOR: BEHAVIOR_ID: SEC_011
        """
        with patch.dict(os.environ, {}, clear=True):
            manager = SecretsManager()
            result = manager._load_from_env()

            assert "DATABASE_URL" not in result

    def test_load_from_env_partial(self):
        """
        BEHAVIOR_ID: SEC_043
        BEHAVIOR: BEHAVIOR_ID: SEC_012
        """
        env = {"DATABASE_URL": "postgres://db", "CLERK_SECRET_KEY": "key123"}

        with patch.dict(os.environ, env):
            manager = SecretsManager()
            result = manager._load_from_env()

            assert "DATABASE_URL" in result
            assert "CLERK_SECRET_KEY" in result
            assert "REDIS_URL" not in result

    def test_load_from_env_required_list(self):
        """
        BEHAVIOR_ID: SEC_044
        BEHAVIOR: BEHAVIOR_ID: SEC_013
        """
        env = {
            "DATABASE_URL": "db-url",
            "REDIS_URL": "redis-url",
            "GOOGLE_API_KEY": "google-key",
            "CLERK_SECRET_KEY": "clerk-key",
            "NEO4J_PASSWORD": "neo4j-pass",
        }

        with patch.dict(os.environ, env):
            manager = SecretsManager()
            result = manager._load_from_env()

            assert len(result) == 5


class TestFetchSecrets:
    """
    TEST ID: SEC_014-020
    BEHAVIOR: Secrets fetching from Doppler or env
    """

    @pytest.mark.asyncio
    async def test_fetch_returns_cached_when_fresh(self):
        """
        BEHAVIOR: Fresh cache returned without API call.
        """
        manager = SecretsManager()
        manager._secrets_cache = {"API_KEY": "cached-value"}
        manager._cache_loaded_at = datetime.now(timezone.utc)

        result = await manager.fetch_secrets()

        assert result == {"API_KEY": "cached-value"}

    @pytest.mark.asyncio
    async def test_fetch_falls_back_to_env_when_no_token(self):
        """
        BEHAVIOR: No Doppler token uses env fallback.
        """
        env = {"DATABASE_URL": "env-db-url"}

        with patch.dict(os.environ, env, clear=True):
            manager = SecretsManager()
            # Ensure no token
            manager.doppler_token = None

            result = await manager.fetch_secrets()

            assert result["DATABASE_URL"] == "env-db-url"
            assert manager._cache_loaded_at is not None

    @pytest.mark.asyncio
    async def test_fetch_updates_cache(self):
        """
        BEHAVIOR: Fetch updates cache with new data.
        """
        with patch.dict(os.environ, {"DATABASE_URL": "new-db"}):
            manager = SecretsManager()
            manager.doppler_token = None

            await manager.fetch_secrets()

            assert manager._secrets_cache["DATABASE_URL"] == "new-db"


class TestGetSecret:
    """
    TEST ID: SEC_021-026
    BEHAVIOR: Get individual secret
    """

    def test_get_secret_from_fresh_cache(self):
        """
        BEHAVIOR_ID: SEC_045
        BEHAVIOR: BEHAVIOR_ID: SEC_014
        """
        manager = SecretsManager()
        manager._secrets_cache = {"MY_KEY": "my-value"}
        manager._cache_loaded_at = datetime.now(timezone.utc)

        result = manager.get_secret("MY_KEY")

        assert result == "my-value"

    def test_get_secret_falls_back_to_env(self):
        """
        BEHAVIOR_ID: SEC_046
        BEHAVIOR: BEHAVIOR_ID: SEC_015
        """
        env = {"ENV_KEY": "env-value"}

        with patch.dict(os.environ, env):
            manager = SecretsManager()
            manager._secrets_cache = {}
            manager._cache_loaded_at = None

            result = manager.get_secret("ENV_KEY")

            assert result == "env-value"

    def test_get_secret_returns_none_when_missing(self):
        """
        BEHAVIOR_ID: SEC_047
        BEHAVIOR: BEHAVIOR_ID: SEC_016
        """
        with patch.dict(os.environ, {}, clear=True):
            manager = SecretsManager()
            manager._secrets_cache = {}
            manager._cache_loaded_at = None

            result = manager.get_secret("NONEXISTENT")

            assert result is None

    def test_get_secret_stale_cache_checks_env(self):
        """
        BEHAVIOR_ID: SEC_048
        BEHAVIOR: BEHAVIOR_ID: SEC_017
        """
        env = {"STALE_KEY": "env-fallback"}

        with patch.dict(os.environ, env):
            manager = SecretsManager()
            manager._secrets_cache = {"STALE_KEY": "cached"}
            manager._cache_loaded_at = datetime.now(timezone.utc) - timedelta(seconds=400)
            manager._cache_ttl_seconds = 300

            result = manager.get_secret("STALE_KEY")

            # Should check env when cache is stale
            assert result == "env-fallback"


class TestEdgeCases:
    """
    TEST ID: SEC_027-030
    BEHAVIOR: Edge cases and error handling
    """

    def test_unicode_secret_values(self):
        """
        BEHAVIOR_ID: SEC_049
        BEHAVIOR: BEHAVIOR_ID: SEC_018
        """
        manager = SecretsManager()
        manager._secrets_cache = {"UNICODE_KEY": "值 🎉 मूल्य"}
        manager._cache_loaded_at = datetime.now(timezone.utc)

        result = manager.get_secret("UNICODE_KEY")

        assert result == "值 🎉 मूल्य"

    def test_empty_secret_value(self):
        """
        BEHAVIOR_ID: SEC_050
        BEHAVIOR: BEHAVIOR_ID: SEC_019
        """
        manager = SecretsManager()
        manager._secrets_cache = {"EMPTY_KEY": ""}
        manager._cache_loaded_at = datetime.now(timezone.utc)

        result = manager.get_secret("EMPTY_KEY")

        assert result == ""

    def test_long_secret_value(self):
        """
        BEHAVIOR_ID: SEC_051
        BEHAVIOR: BEHAVIOR_ID: SEC_020
        """
        long_value = "x" * 10000
        manager = SecretsManager()
        manager._secrets_cache = {"LONG_KEY": long_value}
        manager._cache_loaded_at = datetime.now(timezone.utc)

        result = manager.get_secret("LONG_KEY")

        assert result == long_value

    def test_special_characters_in_secret(self):
        """
        BEHAVIOR_ID: SEC_052
        BEHAVIOR: BEHAVIOR_ID: SEC_021
        """
        special = "!@#$%^&*()_+-=[]{}|;':\",./<>?\\n\\t"
        manager = SecretsManager()
        manager._secrets_cache = {"SPECIAL_KEY": special}
        manager._cache_loaded_at = datetime.now(timezone.utc)

        result = manager.get_secret("SPECIAL_KEY")

        assert result == special


# --- MERGED FROM test_secrets_comprehensive.py ---

"""Risk-based comprehensive tests for Secrets Manager.

Risk Score: 1.26 (Secrets management - data leakage risk)
Focus: Secret fetching, caching, fallback behavior, TTL management
"""

import pytest
import os
from datetime import datetime, timezone, timedelta
from unittest.mock import patch, AsyncMock, MagicMock
from hypothesis import given, settings
import hypothesis.strategies as st
from apps.backend.infrastructure.privacy.secrets import SecretsManager, secrets_manager


# ============================================================================
# A. INITIALIZATION (CRITICAL)
# ============================================================================

class TestInitialization:
    """CRITICAL: Manager must initialize with correct configuration."""

    def test_reads_doppler_token_from_env(self):
        """
        BEHAVIOR_ID: SEC_053
        BEHAVIOR: BEHAVIOR_ID: SEC_022
        """
        with patch.dict(os.environ, {"DOPPLER_TOKEN": "test_token_123"}):
            manager = SecretsManager()
            
            assert manager.doppler_token == "test_token_123"

    def test_reads_project_config_from_env(self):
        """
        BEHAVIOR_ID: SEC_054
        BEHAVIOR: BEHAVIOR_ID: SEC_023
        """
        with patch.dict(os.environ, {"DOPPLER_PROJECT": "test-project", "DOPPLER_CONFIG": "dev"}):
            manager = SecretsManager()
            
            assert manager.project == "test-project"
            assert manager.config == "dev"

    def test_uses_defaults_when_env_missing(self):
        """
        BEHAVIOR_ID: SEC_055
        BEHAVIOR: BEHAVIOR_ID: SEC_024
        """
        with patch.dict(os.environ, {}, clear=True):
            manager = SecretsManager()
            
            assert manager.project == "bharatmarket-ai"
            assert manager.config == "prd"
            assert manager.doppler_token is None

    def test_reads_cache_ttl_from_env(self):
        """
        BEHAVIOR_ID: SEC_056
        BEHAVIOR: BEHAVIOR_ID: SEC_025
        """
        with patch.dict(os.environ, {"SECRETS_CACHE_TTL_SECONDS": "600"}):
            manager = SecretsManager()
            
            assert manager._cache_ttl_seconds == 600


# ============================================================================
# B. CACHE MANAGEMENT (CRITICAL)
# ============================================================================

class TestCacheManagement:
    """CRITICAL: Cache must respect TTL and freshness."""

    @pytest.mark.asyncio
    async def test_returns_cached_when_fresh(self):
        """CRITICAL: Must return cached secrets when cache is fresh."""
        manager = SecretsManager()
        manager._secrets_cache = {"API_KEY": "cached_value"}
        manager._cache_loaded_at = datetime.now(timezone.utc)
        manager._cache_ttl_seconds = 300
        
        secrets = await manager.fetch_secrets()
        
        assert secrets == {"API_KEY": "cached_value"}

    @pytest.mark.asyncio
    async def test_fetches_when_cache_expired(self):
        """CRITICAL: Must fetch new secrets when cache expired."""
        manager = SecretsManager()
        manager._secrets_cache = {"OLD": "value"}
        manager._cache_loaded_at = datetime.now(timezone.utc) - timedelta(seconds=400)
        manager._cache_ttl_seconds = 300
        manager.doppler_token = "test_token"
        
        with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
            mock_response = MagicMock()
            mock_response.json.return_value = {"API_KEY": {"raw": "new_value"}}
            mock_response.raise_for_status = MagicMock()
            mock_get.return_value = mock_response
            
            secrets = await manager.fetch_secrets()
            
            assert secrets == {"API_KEY": "new_value"}
            mock_get.assert_called_once()

    def test_cache_freshness_check(self):
        """
        BEHAVIOR_ID: SEC_057
        BEHAVIOR: BEHAVIOR_ID: SEC_026
        """
        manager = SecretsManager()
        manager._cache_ttl_seconds = 300
        
        # No cache
        assert manager._is_cache_fresh() is False
        
        # Fresh cache
        manager._secrets_cache = {"key": "value"}
        manager._cache_loaded_at = datetime.now(timezone.utc)
        assert manager._is_cache_fresh() is True
        
        # Expired cache
        manager._cache_loaded_at = datetime.now(timezone.utc) - timedelta(seconds=400)
        assert manager._is_cache_fresh() is False


# ============================================================================
# C. DOPPLER API INTEGRATION (CRITICAL)
# ============================================================================

class TestDopplerAPIIntegration:
    """CRITICAL: Must fetch secrets from Doppler API correctly."""

    @pytest.mark.asyncio
    async def test_calls_doppler_api(self):
        """CRITICAL: Must call Doppler API with correct parameters."""
        manager = SecretsManager()
        manager.doppler_token = "test_token"
        manager.project = "test-project"
        manager.config = "dev"
        
        with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
            mock_response = MagicMock()
            mock_response.json.return_value = {"API_KEY": {"raw": "secret_value"}}
            mock_response.raise_for_status = MagicMock()
            mock_get.return_value = mock_response
            
            secrets = await manager.fetch_secrets()
            
            mock_get.assert_called_once()
            call_args = mock_get.call_args
            assert call_args.kwargs["headers"]["Authorization"] == "Bearer test_token"
            assert call_args.kwargs["params"]["project"] == "test-project"
            assert call_args.kwargs["params"]["config"] == "dev"

    @pytest.mark.asyncio
    async def test_parses_doppler_response(self):
        """CRITICAL: Must parse Doppler response format correctly."""
        manager = SecretsManager()
        manager.doppler_token = "test_token"
        
        with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
            mock_response = MagicMock()
            mock_response.json.return_value = {
                "DATABASE_URL": {"raw": "postgres://localhost/db"},
                "API_KEY": {"raw": "secret123"},
            }
            mock_response.raise_for_status = MagicMock()
            mock_get.return_value = mock_response
            
            secrets = await manager.fetch_secrets()
            
            assert secrets["DATABASE_URL"] == "postgres://localhost/db"
            assert secrets["API_KEY"] == "secret123"

    @pytest.mark.asyncio
    async def test_handles_api_error(self):
        """CRITICAL: Must handle API errors gracefully."""
        manager = SecretsManager()
        manager.doppler_token = "test_token"
        
        with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
            mock_get.side_effect = Exception("Connection failed")
            
            with pytest.raises(Exception):
                await manager.fetch_secrets()


# ============================================================================
# D. FALLBACK TO ENVIRONMENT (CRITICAL)
# ============================================================================

class TestFallbackToEnvironment:
    """CRITICAL: Must fall back to environment when Doppler unavailable."""

    @pytest.mark.asyncio
    async def test_fallback_when_no_token(self):
        """CRITICAL: Must load from environment when no Doppler token."""
        manager = SecretsManager()
        manager.doppler_token = None
        
        with patch.dict(os.environ, {
            "DATABASE_URL": "postgres://localhost/db",
            "REDIS_URL": "redis://localhost:6379",
        }):
            secrets = await manager.fetch_secrets()
            
            assert "DATABASE_URL" in secrets
            assert "REDIS_URL" in secrets

    @pytest.mark.asyncio
    async def test_get_secret_uses_cache_first(self):
        """CRITICAL: get_secret must use cache first."""
        manager = SecretsManager()
        manager._secrets_cache = {"API_KEY": "cached_value"}
        manager._cache_loaded_at = datetime.now(timezone.utc)
        manager._cache_ttl_seconds = 300
        
        secret = manager.get_secret("API_KEY")
        
        assert secret == "cached_value"

    def test_get_secret_falls_back_to_env_extended(self):
        """
        BEHAVIOR_ID: SEC_058
        BEHAVIOR: BEHAVIOR_ID: SEC_027
        """
        manager = SecretsManager()
        manager._secrets_cache = {}

        with patch.dict(os.environ, {"API_KEY": "env_value"}):
            secret = manager.get_secret("API_KEY")

            assert secret == "env_value"

    def test_get_secret_returns_none_when_missing_extended(self):
        """
        BEHAVIOR_ID: SEC_059
        BEHAVIOR: BEHAVIOR_ID: SEC_028
        """
        manager = SecretsManager()
        manager._secrets_cache = {}

        secret = manager.get_secret("NONEXISTENT_KEY")

        assert secret is None


# ============================================================================
# E. EDGE CASES
# ============================================================================

class TestEdgeCases:
    """HIGH: Must handle edge cases."""

    @pytest.mark.asyncio
    async def test_handles_empty_secrets_response(self):
        """EDGE: Must handle empty secrets from Doppler."""
        manager = SecretsManager()
        manager.doppler_token = "test_token"
        
        with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
            mock_response = MagicMock()
            mock_response.json.return_value = {}
            mock_response.raise_for_status = MagicMock()
            mock_get.return_value = mock_response
            
            secrets = await manager.fetch_secrets()
            
            assert secrets == {}

    def test_loads_required_secrets_list(self):
        """
        BEHAVIOR_ID: SEC_060
        BEHAVIOR: BEHAVIOR_ID: SEC_029
        """
        manager = SecretsManager()
        
        with patch.dict(os.environ, {
            "DATABASE_URL": "postgres://localhost/db",
            "GOOGLE_API_KEY": "google_key",
        }):
            secrets = manager._load_from_env()
            
            # Should include all required that are present
            assert "DATABASE_URL" in secrets
            assert "GOOGLE_API_KEY" in secrets


# ============================================================================
# F. SINGLETON INSTANCE
# ============================================================================

class TestSingletonInstance:
    """HIGH: Global secrets_manager must be available."""

    def test_secrets_manager_global_instance_exists(self):
        """
        BEHAVIOR_ID: SEC_061
        BEHAVIOR: BEHAVIOR_ID: SEC_030
        """
        assert secrets_manager is not None
        assert isinstance(secrets_manager, SecretsManager)


# ============================================================================
# G. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    @pytest.mark.asyncio
    async def test_fetch_secrets_returns_dict(self):
        """CRITICAL: fetch_secrets must return dict."""
        manager = SecretsManager()
        manager._secrets_cache = {"key": "value"}
        manager._cache_loaded_at = datetime.now(timezone.utc)
        manager._cache_ttl_seconds = 300
        
        result = await manager.fetch_secrets()
        
        assert isinstance(result, dict)

    def test_get_secret_returns_optional_str(self):
        """
        BEHAVIOR_ID: SEC_062
        BEHAVIOR: BEHAVIOR_ID: SEC_031
        """
        manager = SecretsManager()
        
        # Returns None when not found
        result = manager.get_secret("NONEXISTENT")
        assert result is None or isinstance(result, str)

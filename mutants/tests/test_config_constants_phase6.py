"""Comprehensive tests for config_loader.py and constants.py - Phase 6+ coverage uplift.

Targets:
- config_loader.py (111 lines, 0% -> 80%+)
- constants.py (42 lines, 0% -> 100%)
"""

from pathlib import Path
from unittest.mock import MagicMock, patch, mock_open


# ============================================================================
# Constants Tests
# ============================================================================


class TestConstants:
    """Tests for constants module."""

    def test_dpdpa_constants(self):
        """Test DPDPA compliance constants."""
        from backend.services.constants import (
            SLA_GRIEVANCE_USER_DAYS,
            SLA_GRIEVANCE_INTERNAL_DAYS,
            CONSENT_DEFAULT_EXPIRY_DAYS,
        )

        assert SLA_GRIEVANCE_USER_DAYS == 30
        assert SLA_GRIEVANCE_INTERNAL_DAYS == 30
        assert CONSENT_DEFAULT_EXPIRY_DAYS == 365

    def test_data_retention_constants(self):
        """Test data retention constants."""
        from backend.services.constants import (
            DATA_RETENTION_DAYS,
            SECONDS_PER_DAY,
            DATA_RETENTION_SECONDS,
        )

        assert DATA_RETENTION_DAYS == 30
        assert SECONDS_PER_DAY == 86_400
        assert DATA_RETENTION_SECONDS == 86_400 * 30

    def test_attribution_constant(self):
        """Test attribution constant."""
        from backend.services.constants import ATTRIBUTION_HALF_LIFE_DAYS

        assert ATTRIBUTION_HALF_LIFE_DAYS == 7

    def test_coverage_threshold(self):
        """Test coverage threshold constant."""
        from backend.services.constants import COVERAGE_THRESHOLD

        assert COVERAGE_THRESHOLD == 90

    def test_audit_log_events(self):
        """Test audit log event name constants."""
        from backend.services.constants import (
            LOG_DATA_CORRECTED,
            LOG_DATA_ERASED,
            LOG_GRIEVANCE_FILED,
            LOG_GRIEVANCE_STORED,
            LOG_CONSENT_REQUESTED,
            LOG_CONSENT_GRANTED,
            LOG_CONSENT_WITHDRAWN,
        )

        assert LOG_DATA_CORRECTED == "DATA_CORRECTED"
        assert LOG_DATA_ERASED == "DATA_ERASED"
        assert LOG_GRIEVANCE_FILED == "GRIEVANCE_FILED"
        assert LOG_GRIEVANCE_STORED == "GRIEVANCE_STORED"
        assert LOG_CONSENT_REQUESTED == "CONSENT_REQUESTED"
        assert LOG_CONSENT_GRANTED == "CONSENT_GRANTED"
        assert LOG_CONSENT_WITHDRAWN == "CONSENT_WITHDRAWN"

    def test_log_format_strings(self):
        """Test log format string constants."""
        from backend.services.constants import (
            LOG_FORMAT_CORRECTION,
            LOG_FORMAT_ERASURE,
            LOG_FORMAT_GRIEVANCE,
            LOG_FORMAT_CONSENT,
        )

        # Verify format strings contain expected placeholders
        assert "{event}" in LOG_FORMAT_CORRECTION
        assert "{user_id}" in LOG_FORMAT_CORRECTION
        assert "{event}" in LOG_FORMAT_ERASURE
        assert "{event}" in LOG_FORMAT_GRIEVANCE
        assert "{ref_id}" in LOG_FORMAT_GRIEVANCE
        assert "{deadline}" in LOG_FORMAT_GRIEVANCE
        assert "{purpose}" in LOG_FORMAT_CONSENT


# ============================================================================
# Config Loader Tests
# ============================================================================


class TestRepoRoot:
    """Tests for _repo_root function."""

    def test_repo_root_returns_path(self):
        """Test _repo_root returns a Path object."""
        from backend.services.config_loader import _repo_root

        result = _repo_root()

        assert isinstance(result, Path)
        assert result.exists()


class TestLoadCitiesData:
    """Tests for _load_cities_data function."""

    def test_load_cities_file_not_found(self):
        """Test loading when cities file not found."""
        from backend.services.config_loader import _load_cities_data

        with patch("backend.services.config_loader._repo_root") as mock_root:
            mock_path = MagicMock()
            mock_path.__truediv__ = MagicMock(return_value=mock_path)
            mock_path.exists = MagicMock(return_value=False)
            mock_root.return_value = mock_path

            with patch("backend.services.config_loader.logger") as mock_logger:
                result = _load_cities_data()

                assert result == {}
                mock_logger.warning.assert_called_once()

    def test_load_cities_success(self):
        """Test successful cities loading."""
        from backend.services.config_loader import _load_cities_data

        yaml_content = """
cities:
  mumbai:
    name: Mumbai
    state: Maharashtra
  delhi:
    name: Delhi
    state: Delhi
"""

        with patch("backend.services.config_loader._repo_root") as mock_root:
            mock_path = MagicMock()
            mock_path.__truediv__ = MagicMock(return_value=mock_path)
            mock_path.exists = MagicMock(return_value=True)
            mock_root.return_value = mock_path

            with patch("builtins.open", mock_open(read_data=yaml_content)):
                with patch(
                    "yaml.safe_load",
                    return_value={
                        "cities": {
                            "mumbai": {"name": "Mumbai", "state": "Maharashtra"},
                            "delhi": {"name": "Delhi", "state": "Delhi"},
                        }
                    },
                ):
                    with patch(
                        "backend.services.config_loader.CitiesData"
                    ) as mock_schema:
                        # Mock the schema validation
                        mock_validated = MagicMock()
                        mock_validated.cities = {
                            "mumbai": MagicMock(
                                model_dump=lambda: {
                                    "name": "Mumbai",
                                    "state": "Maharashtra",
                                }
                            ),
                            "delhi": MagicMock(
                                model_dump=lambda: {"name": "Delhi", "state": "Delhi"}
                            ),
                        }
                        mock_schema.return_value = mock_validated

                        result = _load_cities_data()

                        assert "mumbai" in result
                        assert "delhi" in result

    def test_load_cities_validation_error(self):
        """Test cities loading with validation error."""
        from backend.services.config_loader import _load_cities_data

        yaml_content = """
cities:
  mumbai:
    name: Mumbai
"""

        with patch("backend.services.config_loader._repo_root") as mock_root:
            mock_path = MagicMock()
            mock_path.__truediv__ = MagicMock(return_value=mock_path)
            mock_path.exists = MagicMock(return_value=True)
            mock_root.return_value = mock_path

            with patch("builtins.open", mock_open(read_data=yaml_content)):
                with patch(
                    "yaml.safe_load",
                    return_value={"cities": {"mumbai": {"name": "Mumbai"}}},
                ):
                    with patch(
                        "backend.services.config_loader.CitiesData",
                        side_effect=Exception("Validation failed"),
                    ):
                        with patch(
                            "backend.services.config_loader.logger"
                        ) as mock_logger:
                            result = _load_cities_data()

                            assert "mumbai" in result  # Should return raw data
                            mock_logger.warning.assert_called()


class TestLoadCities:
    """Tests for load_cities function."""

    def test_load_cities_singleton(self):
        """Test load_cities uses singleton pattern."""
        from backend.services.config_loader import load_cities, reset_config_loader

        # Reset first
        reset_config_loader()

        with patch("backend.services.config_loader._load_cities_data") as mock_load:
            mock_load.return_value = {"mumbai": {"name": "Mumbai"}}

            # First call
            result1 = load_cities()
            # Second call - should use cached data
            result2 = load_cities()

            # Should only load once
            mock_load.assert_called_once()
            assert result1 == result2


class TestLoadFestivalsData:
    """Tests for _load_festivals_data function."""

    def test_load_festivals_file_not_found(self):
        """Test loading when festivals file not found."""
        from backend.services.config_loader import _load_festivals_data

        with patch("backend.services.config_loader._repo_root") as mock_root:
            mock_path = MagicMock()
            mock_path.__truediv__ = MagicMock(return_value=mock_path)
            mock_path.exists = MagicMock(return_value=False)
            mock_root.return_value = mock_path

            with patch("backend.services.config_loader.logger") as mock_logger:
                result = _load_festivals_data()

                assert result == {}
                mock_logger.warning.assert_called_once()

    def test_load_festivals_success(self):
        """Test successful festivals loading."""
        from backend.services.config_loader import _load_festivals_data

        with patch("backend.services.config_loader._repo_root") as mock_root:
            mock_path = MagicMock()
            mock_path.__truediv__ = MagicMock(return_value=mock_path)
            mock_path.exists = MagicMock(return_value=True)
            mock_root.return_value = mock_path

            with patch("builtins.open", mock_open(read_data="")):
                with patch(
                    "yaml.safe_load",
                    return_value={
                        "festivals": {
                            "diwali": {
                                "name": "Diwali",
                                "description": "Festival of lights",
                            }
                        }
                    },
                ):
                    with patch(
                        "backend.services.config_loader.FestivalsData"
                    ) as mock_schema:
                        # Mock the schema validation
                        mock_validated = MagicMock()
                        mock_validated.festivals = {
                            "diwali": MagicMock(
                                model_dump=lambda: {
                                    "name": "Diwali",
                                    "description": "Festival of lights",
                                }
                            )
                        }
                        mock_schema.return_value = mock_validated

                        result = _load_festivals_data()

                        assert "diwali" in result

    def test_load_festivals_validation_error(self):
        """Test festivals loading with validation error."""
        from backend.services.config_loader import _load_festivals_data

        with patch("backend.services.config_loader._repo_root") as mock_root:
            mock_path = MagicMock()
            mock_path.__truediv__ = MagicMock(return_value=mock_path)
            mock_path.exists = MagicMock(return_value=True)
            mock_root.return_value = mock_path

            with patch("builtins.open", mock_open(read_data="")):
                with patch(
                    "yaml.safe_load",
                    return_value={"festivals": {"diwali": {"name": "Diwali"}}},
                ):
                    with patch(
                        "backend.services.config_loader.FestivalsData",
                        side_effect=Exception("Validation failed"),
                    ):
                        with patch(
                            "backend.services.config_loader.logger"
                        ) as mock_logger:
                            result = _load_festivals_data()

                            assert "diwali" in result  # Should return raw data
                            mock_logger.warning.assert_called()


class TestLoadFestivals:
    """Tests for load_festivals function."""

    def test_load_festivals_singleton(self):
        """Test load_festivals uses singleton pattern."""
        from backend.services.config_loader import load_festivals, reset_config_loader

        # Reset first
        reset_config_loader()

        with patch("backend.services.config_loader._load_festivals_data") as mock_load:
            mock_load.return_value = {"diwali": {"name": "Diwali"}}

            # First call
            result1 = load_festivals()
            # Second call - should use cached data
            result2 = load_festivals()

            # Should only load once
            mock_load.assert_called_once()
            assert result1 == result2


class TestResetConfigLoader:
    """Tests for reset_config_loader function."""

    def test_reset_config_loader(self):
        """Test reset_config_loader clears singletons."""
        from backend.services.config_loader import (
            reset_config_loader,
            load_cities,
            load_festivals,
        )

        with patch("backend.services.config_loader._load_cities_data") as mock_cities:
            mock_cities.return_value = {"mumbai": {}}
            with patch(
                "backend.services.config_loader._load_festivals_data"
            ) as mock_festivals:
                mock_festivals.return_value = {"diwali": {}}

                # Load data
                load_cities()
                load_festivals()

                # Reset
                with patch("backend.services.config_loader.logger") as mock_logger:
                    reset_config_loader()

                    mock_logger.info.assert_called_once()


# ============================================================================
# Integration Tests
# ============================================================================


class TestConfigLoaderIntegration:
    """Integration tests for config_loader module."""

    def test_full_config_workflow(self):
        """Test full config loading workflow."""
        from backend.services.config_loader import (
            reset_config_loader,
            load_cities,
            load_festivals,
        )

        # Reset state
        reset_config_loader()

        # Mock both config files
        cities_yaml = """
cities:
  mumbai:
    name: Mumbai
    state: Maharashtra
"""
        festivals_yaml = """
festivals:
  diwali:
    name: Diwali
    description: Festival of lights
"""

        with patch("backend.services.config_loader._repo_root") as mock_root:
            mock_path = MagicMock()

            def side_effect_truediv(other):
                result = MagicMock()
                result.exists = MagicMock(return_value=True)
                result.__str__ = lambda x: str(other)
                return result

            mock_path.__truediv__ = side_effect_truediv
            mock_root.return_value = mock_path

            with patch("builtins.open", mock_open(read_data=cities_yaml)):
                with patch(
                    "yaml.safe_load",
                    side_effect=[
                        {"cities": {"mumbai": {"name": "Mumbai"}}},
                        {"festivals": {"diwali": {"name": "Diwali"}}},
                    ],
                ):
                    with patch(
                        "backend.services.config_loader.CitiesData"
                    ) as mock_cities_schema:
                        with patch(
                            "backend.services.config_loader.FestivalsData"
                        ) as mock_festivals_schema:
                            # Mock schemas
                            mock_cities_validated = MagicMock()
                            mock_cities_validated.cities = {
                                "mumbai": MagicMock(
                                    model_dump=lambda: {"name": "Mumbai"}
                                )
                            }
                            mock_cities_schema.return_value = mock_cities_validated

                            mock_festivals_validated = MagicMock()
                            mock_festivals_validated.festivals = {
                                "diwali": MagicMock(
                                    model_dump=lambda: {"name": "Diwali"}
                                )
                            }
                            mock_festivals_schema.return_value = (
                                mock_festivals_validated
                            )

                            cities = load_cities()
                            festivals = load_festivals()

                            assert "mumbai" in cities
                            assert "diwali" in festivals

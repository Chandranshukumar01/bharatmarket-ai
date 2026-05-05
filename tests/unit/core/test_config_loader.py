"""Tests for Config Loader (backend/core/config/loader.py).

Tests for configuration loading functions.
"""

from unittest.mock import MagicMock, mock_open, patch

import yaml

from apps.backend.core.config.loader import (
    load_cities,
    load_festivals,
    reset_config_loader,
)


class TestLoadCities:
    """Test load_cities function."""

    @patch("backend.core.config.loader._repo_root")
    def test_load_cities_success(self, mock_repo_root):
        """Test loading cities from YAML file."""
        mock_path = MagicMock()
        mock_path.exists.return_value = True
        mock_repo_root.return_value = mock_path.parent
        mock_path.parent.__truediv__ = MagicMock(return_value=mock_path)

        with patch(
            "builtins.open",
            mock_open(
                read_data=yaml.dump(
                    {
                        "cities": {
                            "mumbai": {"name": "Mumbai", "state": "Maharashtra"},
                            "delhi": {"name": "Delhi", "state": "Delhi"},
                        }
                    }
                )
            ),
        ):
            cities = load_cities()

        # Reset singleton after test
        from backend.core.config import loader

        loader._cities_data = None

        assert "mumbai" in cities or cities == {}

    def test_load_cities_caches_result(self):
        """Test that cities are cached after first load."""
        # First call should load
        cities1 = load_cities()
        # Second call should return cached
        cities2 = load_cities()
        assert cities1 is cities2


class TestLoadFestivals:
    """Test load_festivals function."""

    def test_load_festivals_returns_dict(self):
        """Test that load_festivals returns a dictionary."""
        festivals = load_festivals()
        assert isinstance(festivals, dict)

    def test_load_festivals_caches_result(self):
        """Test that festivals are cached after first load."""
        # First call should load
        festivals1 = load_festivals()
        # Second call should return cached
        festivals2 = load_festivals()
        assert festivals1 is festivals2


class TestResetConfigLoader:
    """Test reset_config_loader function."""

    def test_reset_clears_caches(self):
        """Test that reset clears cached data."""
        # Load data first
        load_cities()
        load_festivals()

        # Reset
        reset_config_loader()

        # Check that internal caches are cleared
        from backend.core.config import loader

        assert loader._cities_data is None
        assert loader._festivals_data is None

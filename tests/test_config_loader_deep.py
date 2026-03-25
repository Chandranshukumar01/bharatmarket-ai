"""Deep behavioral tests for Config Loader Service.

Coverage Goal: 90%+ for config_loader.py
"""

import pytest
from pathlib import Path
from unittest.mock import patch, mock_open, MagicMock
import yaml

from backend.services.config_loader import (
    _repo_root,
    load_cities,
    load_festivals,
)


# =============================================================================
# Test _repo_root
# =============================================================================

def test_repo_root():
    """Test _repo_root returns correct path (Line 21-22)."""
    result = _repo_root()
    
    # Should be 2 parents up from the file location
    assert isinstance(result, Path)
    assert result.exists()
    assert (result / "backend" / "services" / "config_loader.py").exists()


# =============================================================================
# Test load_cities
# =============================================================================

def test_load_cities_success():
    """Test load_cities with valid data (Lines 26-40)."""
    # Clear cache first
    load_cities.cache_clear()
    
    mock_yaml_data = {
        "cities": {
            "jaipur": {
                "name": "Jaipur",
                "state": "Rajasthan",
                "tier": 2
            }
        }
    }
    
    with patch("builtins.open", mock_open(read_data=yaml.dump(mock_yaml_data))):
        with patch("backend.services.config_loader.CitiesData") as mock_schema:
            mock_validated = MagicMock()
            mock_validated.cities = {
                "jaipur": MagicMock(dict=lambda: {"name": "Jaipur", "state": "Rajasthan", "tier": 2})
            }
            mock_schema.return_value = mock_validated
            
            with patch.object(Path, "exists", return_value=True):
                result = load_cities()
                
                assert "jaipur" in result


def test_load_cities_validation_fails():
    """Test load_cities when validation fails (Lines 37-40)."""
    # Clear cache
    load_cities.cache_clear()
    
    mock_yaml_data = {
        "cities": {
            "jaipur": {"name": "Jaipur"}
        }
    }
    
    with patch("builtins.open", mock_open(read_data=yaml.dump(mock_yaml_data))):
        with patch("backend.services.config_loader.CitiesData") as mock_schema:
            mock_schema.side_effect = Exception("Validation error")
            
            with patch("backend.services.config_loader.logger") as mock_logger:
                result = load_cities()
                
                # Should return raw data
                assert "jaipur" in result
                mock_logger.warning.assert_called_once()


def test_load_cities_empty_file():
    """Test load_cities with empty YAML file (Line 30)."""
    # Clear cache
    load_cities.cache_clear()
    
    with patch("builtins.open", mock_open(read_data="")):
        with patch("yaml.safe_load", return_value=None):
            with patch("backend.services.config_loader.CitiesData") as mock_schema:
                mock_schema.return_value = MagicMock(cities={})
                
                result = load_cities()
                
                # Should handle None gracefully
                assert result == {}


def test_load_cities_caching():
    """Test load_cities uses lru_cache (Line 25)."""
    # Clear cache
    load_cities.cache_clear()
    
    mock_yaml_data = {"cities": {}}
    
    call_count = 0
    
    original_load = None
    
    def mock_yaml_safe_load(stream):
        nonlocal call_count
        call_count += 1
        return mock_yaml_data
    
    with patch("yaml.safe_load", side_effect=mock_yaml_safe_load):
        with patch("backend.services.config_loader.CitiesData") as mock_schema:
            mock_schema.return_value = MagicMock(cities={})
            
            # First call
            load_cities()
            # Second call - should use cache
            load_cities()
            
            # yaml.safe_load should only be called once due to caching
            assert call_count == 1


# =============================================================================
# Test load_festivals
# =============================================================================

def test_load_festivals_success():
    """Test load_festivals with valid data (Lines 44-58)."""
    # Clear cache
    load_festivals.cache_clear()
    
    mock_yaml_data = {
        "festivals": {
            "diwali": {
                "name": "Diwali",
                "description": "Festival of lights"
            }
        }
    }
    
    with patch("builtins.open", mock_open(read_data=yaml.dump(mock_yaml_data))):
        with patch("backend.services.config_loader.FestivalsData") as mock_schema:
            mock_festival = MagicMock()
            mock_festival.dict = lambda: {"name": "Diwali", "description": "Festival of lights"}
            mock_validated = MagicMock()
            mock_validated.festivals = {"diwali": mock_festival}
            mock_schema.return_value = mock_validated
            
            with patch("backend.services.config_loader.logger"):
                result = load_festivals()
                
                assert "diwali" in result


def test_load_festivals_validation_fails():
    """Test load_festivals when validation fails (Lines 55-58)."""
    # Clear cache
    load_festivals.cache_clear()
    
    mock_yaml_data = {
        "festivals": {
            "diwali": {"name": "Diwali"}
        }
    }
    
    with patch("builtins.open", mock_open(read_data=yaml.dump(mock_yaml_data))):
        with patch("backend.services.config_loader.FestivalsData") as mock_schema:
            mock_schema.side_effect = Exception("Validation error")
            
            with patch("backend.services.config_loader.logger") as mock_logger:
                result = load_festivals()
                
                # Should return raw data
                assert "diwali" in result
                mock_logger.warning.assert_called_once()


def test_load_festivals_empty_file():
    """Test load_festivals with empty YAML file (Line 48)."""
    # Clear cache
    load_festivals.cache_clear()
    
    with patch("builtins.open", mock_open(read_data="")):
        with patch("yaml.safe_load", return_value=None):
            with patch("backend.services.config_loader.FestivalsData") as mock_schema:
                mock_schema.return_value = MagicMock(festivals={})
                
                result = load_festivals()
                
                # Should handle None gracefully
                assert result == {}


def test_load_festivals_non_dict_values():
    """Test load_festivals handles non-dict festival values (Line 54)."""
    # Clear cache
    load_festivals.cache_clear()
    
    mock_yaml_data = {
        "festivals": {
            "diwali": "simple string festival"  # Non-dict value
        }
    }
    
    with patch("builtins.open", mock_open(read_data=yaml.dump(mock_yaml_data))):
        with patch("backend.services.config_loader.FestivalsData") as mock_schema:
            # Mock festival that's not a dict but has .dict() method
            mock_festival = MagicMock()
            mock_festival.dict = lambda: {"name": "Diwali"}
            mock_validated = MagicMock()
            mock_validated.festivals = {"diwali": mock_festival}
            mock_schema.return_value = mock_validated
            
            with patch("backend.services.config_loader.logger"):
                result = load_festivals()
                
                # Should convert to dict using .dict() method
                assert "diwali" in result


def test_load_festivals_caching():
    """Test load_festivals uses lru_cache (Line 43)."""
    # Clear cache
    load_festivals.cache_clear()
    
    mock_yaml_data = {"festivals": {}}
    
    call_count = 0
    
    def mock_yaml_safe_load(stream):
        nonlocal call_count
        call_count += 1
        return mock_yaml_data
    
    with patch("yaml.safe_load", side_effect=mock_yaml_safe_load):
        with patch("backend.services.config_loader.FestivalsData") as mock_schema:
            mock_schema.return_value = MagicMock(festivals={})
            
            # First call
            load_festivals()
            # Second call - should use cache
            load_festivals()
            
            # yaml.safe_load should only be called once due to caching
            assert call_count == 1


def test_load_festivals_logs_count():
    """Test load_festivals logs the count of loaded festivals (Line 53)."""
    # Clear cache
    load_festivals.cache_clear()
    
    mock_yaml_data = {
        "festivals": {
            "diwali": {"name": "Diwali"},
            "holi": {"name": "Holi"}
        }
    }
    
    with patch("builtins.open", mock_open(read_data=yaml.dump(mock_yaml_data))):
        with patch("backend.services.config_loader.FestivalsData") as mock_schema:
            mock_validated = MagicMock()
            mock_validated.festivals = {
                "diwali": MagicMock(),
                "holi": MagicMock()
            }
            mock_schema.return_value = mock_validated
            
            with patch("backend.services.config_loader.logger") as mock_logger:
                load_festivals()
                
                # Should log the count
                mock_logger.info.assert_called_once()
                assert "2 festivals" in str(mock_logger.info.call_args)

"""Configuration loader with schema validation.

2026 FIX: Removed DI container dependency, uses explicit module-level singletons.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

import yaml
import logging

from backend.models.config_schemas import (
    CitiesData, 
    FestivalsData, 
    DataValidationError
)

# 2026 FIX: Removed get_container import - using explicit singletons

logger = logging.getLogger(__name__)

# Module-level singletons for configuration data
_cities_data: Optional[Dict[str, Any]] = None
_festivals_data: Optional[Dict[str, Any]] = None


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _load_cities_data() -> Dict[str, Any]:
    """Factory for loading cities configuration."""
    path = _repo_root() / "config" / "cities.yaml"
    if not path.exists():
        logger.warning("Cities configuration file not found: %s", path)
        return {}
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    
    # Validate with Pydantic schema - lenient mode
    try:
        validated = CitiesData(**data)
        logger.info(f"Loaded {len(validated.cities)} cities from configuration")
        return {k: v.model_dump() for k, v in validated.cities.items()}
    except Exception as e:
        logger.warning(f"Cities validation warning: {e}")
        # Return raw data for backward compatibility
        return data.get("cities", {})


def load_cities() -> Dict[str, Any]:
    """Load and validate cities configuration via explicit singleton.
    
    2026 FIX: Replaced DI container with explicit module-level singleton.
    Benefits:
    - Explicit dependency (no Service Locator anti-pattern)
    - Proper lifecycle with cleanup
    - Test isolation via reset_config_loader()
    """
    global _cities_data
    if _cities_data is None:
        _cities_data = _load_cities_data()
    return _cities_data


def _load_festivals_data() -> Dict[str, Any]:
    """Factory for loading festivals configuration."""
    path = _repo_root() / "config" / "festivals.yaml"
    if not path.exists():
        logger.warning("Festivals configuration file not found: %s", path)
        return {}
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    
    # Validate with Pydantic schema - lenient mode
    try:
        validated = FestivalsData(**data)
        logger.info(f"Loaded {len(validated.festivals)} festivals from configuration")
        return {
            k: v if isinstance(v, dict) else v.model_dump()
            for k, v in validated.festivals.items()
        }
    except Exception as e:
        logger.warning(f"Festivals validation warning: {e}")
        # Return raw data for backward compatibility
        return data.get("festivals", {})


def load_festivals() -> Dict[str, Any]:
    """Load and validate festivals configuration via explicit singleton.
    
    2026 FIX: Replaced DI container with explicit module-level singleton.
    """
    global _festivals_data
    if _festivals_data is None:
        _festivals_data = _load_festivals_data()
    return _festivals_data


def reset_config_loader() -> None:
    """Reset config loader singletons for testing.
    
    2026 FIX: Explicit reset for test isolation.
    """
    global _cities_data, _festivals_data
    _cities_data = None
    _festivals_data = None
    logger.info("Config loader singletons reset")

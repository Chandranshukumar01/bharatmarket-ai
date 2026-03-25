"""Configuration loader with schema validation."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

import yaml
import logging

from backend.models.config_schemas import (
    CitiesData, 
    FestivalsData, 
    DataValidationError
)

logger = logging.getLogger(__name__)


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


@lru_cache(maxsize=1)
def load_cities() -> Dict[str, Any]:
    """Load and validate cities configuration."""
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


@lru_cache(maxsize=1)
def load_festivals() -> Dict[str, Any]:
    """Load and validate festivals configuration."""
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

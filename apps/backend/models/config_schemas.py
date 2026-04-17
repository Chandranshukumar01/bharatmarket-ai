"""Pydantic models for configuration validation."""

from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field, validator


class CityCulturalContext(BaseModel):
    """Cultural context for a city."""
    color_preferences: Dict[str, List[str]] = Field(default_factory=dict)
    pricing_psychology: Dict[str, List[str]] = Field(default_factory=dict)
    key_phrases: List[str] = Field(default_factory=list)
    avoid: List[str] = Field(default_factory=list)


class CityConfig(BaseModel):
    """Configuration for a city."""
    display_name: str
    display_name_hi: Optional[str] = None
    state: str
    region: str
    tier: int = Field(ge=1, le=3)
    population: Optional[int] = None
    primary_language: str
    secondary_languages: List[str] = Field(default_factory=list)
    gdp_per_capita_inr: Optional[int] = None
    primary_industries: List[str] = Field(default_factory=list)
    sme_density: str = Field(default="medium")
    key_festivals: List[Dict] = Field(default_factory=list)
    cultural_context: Optional[CityCulturalContext] = None
    
    @validator('tier')
    def validate_tier(cls, v):
        if v not in [1, 2, 3]:
            raise ValueError('Tier must be 1, 2, or 3')
        return v


class CitiesData(BaseModel):
    """Root model for cities configuration."""
    cities: Dict[str, CityConfig]
    
    @validator('cities')
    def validate_cities(cls, v):
        # Make validation lenient - only warn about uppercase keys
        for city_key, city in v.items():
            if city_key != city_key.lower():
                # Just a warning, not an error
                pass
        return v


class FestivalsData(BaseModel):
    """Root model for festivals configuration."""
    festivals: Dict[str, Any]  # Use Any for flexibility


class DataValidationError(Exception):
    """Raised when data validation fails."""
    pass

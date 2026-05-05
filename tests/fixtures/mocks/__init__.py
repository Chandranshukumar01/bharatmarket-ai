"""Shared mock fixtures for BharatMarket AI tests.

This module provides standardized mocks for common dependencies
to eliminate Ghost Utility redundancy across test files.
"""

from tests.fixtures.mocks.standard import (
    mock_db_session,
    mock_session_cm,
    mock_resend,
    mock_timegpt,
    mock_redis,
    mock_execute_result,
    sample_campaign_data,
    sample_weekly_stats,
    mock_budget_manager,
)
from tests.fixtures.mocks.config import (
    temp_cities_file,
    temp_festivals_file,
    temp_empty_cities_file,
    temp_empty_festivals_file,
    temp_invalid_yaml_file,
    temp_unicode_config_file,
    temp_large_config_file,
    temp_nested_config_file,
    temp_single_city_file,
)

__all__ = [
    # Standard mocks
    "mock_db_session",
    "mock_session_cm",
    "mock_resend",
    "mock_timegpt",
    "mock_redis",
    "mock_execute_result",
    "sample_campaign_data",
    "sample_weekly_stats",
    "mock_budget_manager",
    # Config fixtures
    "temp_cities_file",
    "temp_festivals_file",
    "temp_empty_cities_file",
    "temp_empty_festivals_file",
    "temp_invalid_yaml_file",
    "temp_unicode_config_file",
    "temp_large_config_file",
    "temp_nested_config_file",
    "temp_single_city_file",
]

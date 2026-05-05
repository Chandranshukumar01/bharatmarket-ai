"""
Services test fixtures - database mocking and async helpers.

V5 FIX: Now uses shared fixtures from tests.fixtures.mocks
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock

# Import shared fixtures to eliminate Ghost Utility redundancy
from tests.fixtures.mocks.standard import (
    mock_db_session,
    mock_session_cm,
)


# Re-export with alias for backward compatibility
@pytest.fixture
def mock_async_session_context(mock_db_session):
    """Provide async context manager for DB sessions."""
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=mock_db_session)
    context.__aexit__ = AsyncMock(return_value=False)
    return context


__all__ = [
    "mock_db_session",
    "mock_session_cm",
    "mock_async_session_context",
    "mock_timegpt",  # Will be imported from shared later
]

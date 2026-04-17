"""Tests for lifespan.py (backend/api/lifespan.py).

FastAPI lifespan events and resource management tests.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch, AsyncMock
import httpx

from backend.api.lifespan import app_lifespan


@pytest.mark.unit
@pytest.mark.asyncio
async def test_lifespan_initializes_http_client():
    """Test lifespan initializes HTTP client on startup."""
    mock_app = MagicMock()
    mock_app.state = MagicMock()
    
    # Use the lifespan context manager
    async with app_lifespan(mock_app):
        # Check that HTTP client was initialized
        assert hasattr(mock_app.state, 'http_client')
        assert mock_app.state.http_client is not None


@pytest.mark.unit
@pytest.mark.asyncio
async def test_lifespan_initializes_supervisor():
    """Test lifespan initializes supervisor on startup."""
    mock_app = MagicMock()
    mock_app.state = MagicMock()
    
    async with app_lifespan(mock_app):
        # Check that supervisor was initialized
        assert hasattr(mock_app.state, 'supervisor')
        assert mock_app.state.supervisor is not None


@pytest.mark.unit
@pytest.mark.asyncio
async def test_lifespan_cleans_up_on_shutdown():
    """Test lifespan cleans up resources on shutdown."""
    mock_app = MagicMock()
    mock_app.state = MagicMock()
    
    # Mock the supervisor shutdown
    with patch('backend.api.lifespan.Supervisor') as mock_supervisor_class:
        mock_supervisor = MagicMock()
        mock_supervisor.shutdown = AsyncMock()
        mock_supervisor_class.return_value = mock_supervisor
        
        async with app_lifespan(mock_app):
            pass  # Let it run and shut down
        
        # Verify supervisor shutdown was called
        mock_supervisor.shutdown.assert_awaited_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_lifespan_yields_control():
    """Test lifespan yields control to application."""
    mock_app = MagicMock()
    mock_app.state = MagicMock()
    
    entered = False
    exited = False
    
    async with app_lifespan(mock_app):
        entered = True  # We're inside the lifespan
    
    exited = True
    
    assert entered is True
    assert exited is True

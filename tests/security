"""Unit tests for competitive_intelligence.py security fixes."""

import pytest
import asyncio
from unittest.mock import patch, MagicMock

# Attempt imports, skipping if dependencies aren't aligned
pytest.importorskip("bs4")
try:
    from backend.services.competitive_intelligence import CompetitiveMonitor
except ImportError:
    pytest.skip("Could not import CompetitiveMonitor", allow_module_level=True)


@pytest.mark.asyncio
async def test_ssrf_protection_blocks_private_ip():
    """Test that private IPs are blocked prior to making the HTTP request."""
    monitor = CompetitiveMonitor()
    
    # Construct a competitor attempting to access AWS metadata
    malicious_competitor = {
        "name": "Hacker",
        "url": "http://169.254.169.254/latest/meta-data/"
    }
    
    # We mock httpx to ensure it is NEVER called
    with patch("httpx.AsyncClient.stream") as mock_stream:
        result = await monitor._scrape_competitor(malicious_competitor)
        
        # httpx should not be invoked
        mock_stream.assert_not_called()
        
        # Result should indicate invalid URL destination (our SSRF blocked error)
        assert result.get("error") == "Invalid URL destination"


@pytest.mark.asyncio
async def test_ssrf_protection_blocks_localhost():
    """Test that loopback IPs are blocked prior to making the HTTP request."""
    monitor = CompetitiveMonitor()
    
    malicious_competitor = {
        "name": "LocalHacker",
        "url": "http://localhost:6379/keys"
    }
    
    with patch("httpx.AsyncClient.stream") as mock_stream:
        # We need to mock DNS resolution so it resolves localhost to 127.0.0.1 immediately
        with patch("socket.gethostbyname", return_value="127.0.0.1"):
            result = await monitor._scrape_competitor(malicious_competitor)
            
            mock_stream.assert_not_called()
            assert result.get("error") == "Invalid URL destination"

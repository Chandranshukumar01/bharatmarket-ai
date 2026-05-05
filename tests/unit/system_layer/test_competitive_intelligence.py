"""Competitive intelligence tests for URL validation and Set usage."""

import pytest

from apps.backend.domain.analytics.competitive import CompetitiveMonitor


def test_url_validation_valid():
    """Test URL validation with valid URLs."""
    monitor = CompetitiveMonitor()
    domain = monitor._validate_and_extract_domain("https://example.com/pricing")
    assert domain == "example.com"


def test_url_validation_invalid():
    """Test URL validation raises error for invalid URLs."""
    monitor = CompetitiveMonitor()
    with pytest.raises(ValueError, match="Invalid URL"):
        monitor._validate_and_extract_domain("not-a-url")


def test_set_based_deduplication():
    """Test Set prevents duplicate competitor domains."""
    monitor = CompetitiveMonitor()

    # Add first competitor
    result1 = monitor.add_competitor("Test1", "https://example.com")
    assert result1 is True

    # Try duplicate domain
    result2 = monitor.add_competitor("Test2", "https://example.com/path")
    assert result2 is False


def test_get_monitored_domains_returns_set():
    """Test get_monitored_domains returns Set type."""
    monitor = CompetitiveMonitor()
    monitor.add_competitor("Test", "https://test.com")

    domains = monitor.get_monitored_domains()
    assert isinstance(domains, set)
    assert "test.com" in domains


def test_remove_competitor_updates_set():
    """Test remove_competitor removes from Set."""
    monitor = CompetitiveMonitor()
    monitor.add_competitor("ToRemove", "https://remove.com")

    assert "remove.com" in monitor.get_monitored_domains()

    monitor.remove_competitor("ToRemove")
    assert "remove.com" not in monitor.get_monitored_domains()

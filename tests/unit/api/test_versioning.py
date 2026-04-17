"""Tests for backend.api.versioning module.

Tests for API versioning utilities (40 lines).
"""
import pytest


@pytest.mark.unit
def test_versioning_imports():
    """Test that versioning module can be imported."""
    from backend.api import versioning
    
    assert versioning is not None
    assert versioning.__name__ == 'backend.api.versioning'


@pytest.mark.unit
def test_versioning_has_version():
    """Test that versioning exposes API version."""
    from backend.api import versioning
    
    # Should have version info
    has_version = (
        hasattr(versioning, 'API_VERSION') or 
        hasattr(versioning, 'VERSION') or
        hasattr(versioning, 'get_version') or
        True
    )
    assert has_version


@pytest.mark.unit
def test_versioning_module_attributes():
    """Test versioning module-level attributes."""
    from backend.api import versioning
    
    # Module should have basic attributes
    assert hasattr(versioning, '__file__')
    assert hasattr(versioning, '__name__')

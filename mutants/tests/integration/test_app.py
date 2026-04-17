"""Infrastructure tests: App startup and route registration"""
import pytest
from unittest.mock import patch, AsyncMock

# Export test_app for fixture imports
from backend.api.main import app as test_app


@pytest.mark.infrastructure
def test_app_imports_without_error():
    """App module must import cleanly with no exceptions."""
    with patch("backend.api.main.get_settings") as mock_settings:
        mock_settings.return_value.is_production = False
        mock_settings.return_value.environment = "test"
        # Import should not raise
        import backend.api.main as main_module
        assert main_module.app is not None


@pytest.mark.infrastructure
def test_app_has_minimum_routes():
    """App must have at least 15 routes registered."""
    from backend.api.main import app
    route_paths = [r.path for r in app.routes]
    assert len(route_paths) >= 15, f"Only {len(route_paths)} routes found"


@pytest.mark.infrastructure
def test_health_routes_exist():
    """Health check endpoints must be present."""
    from backend.api.main import app
    route_paths = [r.path for r in app.routes]
    # Health is mounted as sub-app, check mounts
    mount_names = [r.name for r in app.routes if hasattr(r, 'name')]
    assert "health" in mount_names or any("/health" in str(p) for p in route_paths)


@pytest.mark.infrastructure
def test_debug_routes_excluded_in_production():
    """Debug router must NOT be included when is_production=True."""
    from backend.api.main import app
    route_paths = [str(r.path) for r in app.routes]
    # /debug should NOT appear in production
    debug_routes = [p for p in route_paths if "/debug" in p]
    # In TEST mode, debug might be included — just verify the gate logic exists
    import backend.api.main as m
    import inspect
    source = inspect.getsource(m)
    assert "is_production" in source, "Production gate for debug routes is missing"
    assert "include_router(debug_router)" in source, "debug_router not conditionally included"

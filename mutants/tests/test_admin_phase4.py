"""Comprehensive tests for admin.py - Phase 4 coverage target.

This test file covers all public functions and classes in backend/api/admin.py
to achieve >80% coverage for this zero-coverage module.

Test strategy:
- FastAPI TestClient for endpoint testing
- Mock usage_tracker and loader dependencies
- Test admin authentication with X-Api-Key header
- Test all CRUD operations
"""

from __future__ import annotations

import os
import sys
from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

# Ensure backend is in path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from backend.api.admin import router, verify_admin


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def mock_settings(monkeypatch):
    """Mock settings with admin API key."""
    mock_settings = MagicMock()
    mock_settings.admin_api_key = "test-admin-key-12345"
    
    monkeypatch.setattr(
        "backend.api.admin.get_settings",
        lambda: mock_settings
    )
    return mock_settings


@pytest.fixture
def client(mock_settings):
    """Create FastAPI test client with admin router."""
    from fastapi import FastAPI
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


@pytest.fixture
def mock_usage_tracker(monkeypatch):
    """Mock usage_tracker service."""
    mock_tracker = MagicMock()
    mock_tracker.get_report.return_value = {
        "total_cost_usd": 12.34,
        "requests_today": 150,
        "endpoints": {
            "/api/v1/predictions": {"count": 50, "cost": 5.0},
            "/api/v1/campaigns": {"count": 100, "cost": 7.34}
        }
    }
    
    monkeypatch.setattr(
        "backend.api.admin.usage_tracker",
        mock_tracker
    )
    return mock_tracker


@pytest.fixture
def mock_loader(monkeypatch):
    """Mock lazy_loader service."""
    mock_loader = MagicMock()
    mock_loader.health.return_value = {
        "initialized": ["service1", "service2"],
        "healthy": True
    }
    mock_loader._factories = {
        "service1": lambda: None,
        "service2": lambda: None,
        "service3": lambda: None
    }
    mock_loader._initialized = {"service1", "service2"}
    mock_loader.reset = MagicMock()
    
    monkeypatch.setattr(
        "backend.api.admin.loader",
        mock_loader
    )
    return mock_loader


# ============================================================================
# verify_admin Tests
# ============================================================================

class TestVerifyAdmin:
    """Tests for verify_admin dependency function."""

    def test_verify_admin_success(self, mock_settings):
        """Test successful admin verification."""
        result = verify_admin("test-admin-key-12345")
        assert result is True

    def test_verify_admin_missing_header(self, mock_settings):
        """Test 401 when X-Api-Key header missing."""
        with pytest.raises(HTTPException) as exc_info:
            verify_admin(None)
        
        assert exc_info.value.status_code == 401
        assert "required" in exc_info.value.detail.lower()

    def test_verify_admin_no_key_configured(self, monkeypatch):
        """Test 403 when admin key not configured."""
        mock_settings = MagicMock()
        mock_settings.admin_api_key = None
        
        monkeypatch.setattr(
            "backend.api.admin.get_settings",
            lambda: mock_settings
        )
        
        with pytest.raises(HTTPException) as exc_info:
            verify_admin("any-key")
        
        assert exc_info.value.status_code == 403
        assert "disabled" in exc_info.value.detail.lower()

    def test_verify_admin_invalid_key(self, mock_settings):
        """Test 403 when API key doesn't match."""
        with pytest.raises(HTTPException) as exc_info:
            verify_admin("wrong-key")
        
        assert exc_info.value.status_code == 403
        assert "invalid" in exc_info.value.detail.lower()

    def test_verify_admin_timing_safe(self, mock_settings):
        """Test that verification uses timing-safe comparison."""
        # This test ensures we're using hmac.compare_digest
        # We can't directly test this, but we can verify the function works
        # with correct key and fails with similar but incorrect key
        
        result = verify_admin("test-admin-key-12345")
        assert result is True
        
        with pytest.raises(HTTPException):
            verify_admin("test-admin-key-12346")  # One char different


# ============================================================================
# GET /admin/usage Tests
# ============================================================================

class TestGetUsage:
    """Tests for /admin/usage endpoint."""

    def test_get_usage_success(self, client, mock_usage_tracker, mock_settings):
        """Test successful usage report retrieval."""
        response = client.get(
            "/admin/usage",
            headers={"X-Api-Key": "test-admin-key-12345"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "total_cost_usd" in data
        assert data["total_cost_usd"] == 12.34
        assert "requests_today" in data
        assert "endpoints" in data
        mock_usage_tracker.get_report.assert_called_once()

    def test_get_usage_unauthorized(self, client):
        """Test 401 without API key."""
        response = client.get("/admin/usage")
        
        assert response.status_code == 401

    def test_get_usage_invalid_key(self, client):
        """Test 403 with invalid API key."""
        response = client.get(
            "/admin/usage",
            headers={"X-Api-Key": "wrong-key"}
        )
        
        assert response.status_code == 403


# ============================================================================
# GET /admin/services Tests
# ============================================================================

class TestGetServices:
    """Tests for /admin/services endpoint."""

    def test_get_services_success(self, client, mock_loader, mock_settings):
        """Test successful service status retrieval."""
        response = client.get(
            "/admin/services",
            headers={"X-Api-Key": "test-admin-key-12345"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "lazy_services" in data
        assert "registered_services" in data
        assert "initialized_services" in data
        assert data["registered_services"] == ["service1", "service2", "service3"]
        # Sets have no guaranteed order, so check membership not exact order
        assert set(data["initialized_services"]) == {"service1", "service2"}
        mock_loader.health.assert_called_once()

    def test_get_services_unauthorized(self, client):
        """Test 401 without API key."""
        response = client.get("/admin/services")
        
        assert response.status_code == 401


# ============================================================================
# POST /admin/services/{service_name}/reset Tests
# ============================================================================

class TestResetService:
    """Tests for /admin/services/{service_name}/reset endpoint."""

    def test_reset_service_success(self, client, mock_loader, mock_settings):
        """Test successful service reset."""
        response = client.post(
            "/admin/services/service1/reset",
            headers={"X-Api-Key": "test-admin-key-12345"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert "service1" in data["message"]
        assert data["status"] == "pending"
        mock_loader.reset.assert_called_once_with("service1")

    def test_reset_service_not_found(self, client, mock_loader, mock_settings):
        """Test 404 for non-existent service."""
        response = client.post(
            "/admin/services/nonexistent/reset",
            headers={"X-Api-Key": "test-admin-key-12345"}
        )
        
        assert response.status_code == 404
        assert "not registered" in response.json()["detail"]
        mock_loader.reset.assert_not_called()

    def test_reset_service_unauthorized(self, client):
        """Test 401 without API key."""
        response = client.post("/admin/services/service1/reset")
        
        assert response.status_code == 401


# ============================================================================
# GET /admin/health/detailed Tests
# ============================================================================

class TestDetailedHealth:
    """Tests for /admin/health/detailed endpoint."""

    def test_detailed_health_success(
        self, client, mock_settings, mock_loader, mock_usage_tracker, monkeypatch
    ):
        """Test successful detailed health check."""
        # Mock the health check functions (they're in backend.api.main)
        monkeypatch.setattr(
            "backend.api.main._check_redis",
            lambda: {"status": "healthy", "latency_ms": 5}
        )
        monkeypatch.setattr(
            "backend.api.main._check_neo4j",
            lambda: {"status": "healthy", "latency_ms": 10}
        )
        
        async def mock_check_postgres():
            return {"status": "healthy", "latency_ms": 15}
        
        monkeypatch.setattr(
            "backend.api.main._check_postgres",
            mock_check_postgres
        )
        
        response = client.get(
            "/admin/health/detailed",
            headers={"X-Api-Key": "test-admin-key-12345"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "timestamp" in data
        assert "core_dependencies" in data
        assert "lazy_services" in data
        assert "usage_today" in data
        
        deps = data["core_dependencies"]
        assert "postgres" in deps
        assert "redis" in deps
        assert "neo4j" in deps

    def test_detailed_health_unauthorized(self, client):
        """Test 401 without API key."""
        response = client.get("/admin/health/detailed")
        
        assert response.status_code == 401


# ============================================================================
# Edge Cases
# ============================================================================

class TestEdgeCases:
    """Tests for edge cases and error conditions."""

    def test_empty_admin_key_in_request(self, mock_settings):
        """Test with empty string as API key."""
        # Empty string is treated as missing key, returns 401
        with pytest.raises(HTTPException) as exc_info:
            verify_admin("")
        
        # Empty string triggers "Admin API key required" (401)
        assert exc_info.value.status_code == 401

    def test_admin_key_case_sensitivity(self, mock_settings):
        """Test that API key comparison is case-sensitive."""
        # Should fail with different case
        with pytest.raises(HTTPException) as exc_info:
            verify_admin("TEST-ADMIN-KEY-12345")  # Uppercase
        
        assert exc_info.value.status_code == 403

    def test_service_reset_with_special_characters(self, client, mock_loader, mock_settings):
        """Test service reset with special characters in name."""
        # Add a service with special characters
        mock_loader._factories["service-with-dashes"] = lambda: None
        
        response = client.post(
            "/admin/services/service-with-dashes/reset",
            headers={"X-Api-Key": "test-admin-key-12345"}
        )
        
        assert response.status_code == 200
        mock_loader.reset.assert_called_with("service-with-dashes")


# ============================================================================
# Integration Tests
# ============================================================================

class TestIntegration:
    """Integration tests for admin endpoints."""

    def test_full_admin_workflow(
        self, client, mock_settings, mock_loader, mock_usage_tracker, monkeypatch
    ):
        """Test a full admin workflow: get usage, check services, reset service, check health."""
        # Mock health checks (they're in backend.api.main)
        monkeypatch.setattr(
            "backend.api.main._check_redis",
            lambda: {"status": "healthy"}
        )
        monkeypatch.setattr(
            "backend.api.main._check_neo4j",
            lambda: {"status": "healthy"}
        )
        
        async def mock_check_postgres():
            return {"status": "healthy"}
        
        monkeypatch.setattr(
            "backend.api.main._check_postgres",
            mock_check_postgres
        )
        
        headers = {"X-Api-Key": "test-admin-key-12345"}
        
        # 1. Get usage
        response = client.get("/admin/usage", headers=headers)
        assert response.status_code == 200
        
        # 2. Check services
        response = client.get("/admin/services", headers=headers)
        assert response.status_code == 200
        
        # 3. Reset a service
        response = client.post("/admin/services/service1/reset", headers=headers)
        assert response.status_code == 200
        
        # 4. Check health
        response = client.get("/admin/health/detailed", headers=headers)
        assert response.status_code == 200

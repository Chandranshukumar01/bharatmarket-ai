"""Unit tests for the Admin API security and functionality."""

import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI
from unittest.mock import patch
from types import SimpleNamespace

from backend.api.admin import router

# Setup a test app including the router
app = FastAPI()
app.include_router(router)

client = TestClient(app)

@pytest.fixture
def mock_settings(monkeypatch):
    """Mock the settings to provide a deterministic admin API key."""
    settings = SimpleNamespace(admin_api_key="test_super_secret_admin_key_123!")
    monkeypatch.setattr("backend.api.admin.get_settings", lambda: settings)
    yield settings

@pytest.fixture
def mock_settings_no_key(monkeypatch):
    """Mock the settings with no admin key configured."""
    settings = SimpleNamespace(admin_api_key="")
    monkeypatch.setattr("backend.api.admin.get_settings", lambda: settings)
    yield settings

class TestAdminSecurity:
    """Tests corresponding to the admin.py security fixes."""

    @patch("backend.api.admin.usage_tracker.get_report")
    def test_admin_access_missing_header(self, mock_get_report, mock_settings):
        """Test that requests without the X-API-Key header are rejected with 401."""
        response = client.get("/admin/usage")
        assert response.status_code == 401
        assert response.json() == {"detail": "Admin API key required"}

    @patch("backend.api.admin.usage_tracker.get_report")
    def test_admin_access_invalid_key(self, mock_get_report, mock_settings):
        """Test that requests with an invalid X-API-Key header are rejected with 403."""
        response = client.get(
            "/admin/usage", 
            headers={"X-API-Key": "wrong_key_hacker"}
        )
        assert response.status_code == 403
        assert response.json() == {"detail": "Invalid Admin API key"}

    @patch("backend.api.admin.usage_tracker.get_report")
    def test_admin_access_valid_key(self, mock_get_report, mock_settings):
        """Test that requests with a valid X-API-Key header are accepted."""
        mock_get_report.return_value = {"total_requests": 100}
        
        response = client.get(
            "/admin/usage", 
            headers={"X-API-Key": "test_super_secret_admin_key_123!"}
        )
        assert response.status_code == 200
        assert response.json() == {"total_requests": 100}

    @patch("backend.api.admin.usage_tracker.get_report")
    def test_admin_access_failsafe_no_key_configured(self, mock_get_report, mock_settings_no_key):
        """Test that if the server lacks an admin_api_key in its config, it fails securely."""
        response = client.get(
            "/admin/usage", 
            headers={"X-API-Key": "any_key_at_all"}
        )
        assert response.status_code == 403
        assert response.json()["detail"] == "Admin access disabled (API key not configured)"

    def test_timing_attack_resistance(self, mock_settings):
        """
        Since we use hmac.compare_digest in verify_admin, we can assert
        from code inspection that it is timing attack resistant. 
        We ensure it behaves correctly for length mismatch and substring matches.
        """
        invalid_keys = [
            "test_super_secret_admin_key_123", # missing last char
            "test_super_secret_admin_key_123!_extra", # extra chars
            "test_super_secret_admin_key_123?", # wrong last char
            "", # empty
        ]
        
        for key in invalid_keys:
            response = client.get(
                "/admin/usage", 
                headers={"X-API-Key": key}
            )
            assert response.status_code in (401, 403)

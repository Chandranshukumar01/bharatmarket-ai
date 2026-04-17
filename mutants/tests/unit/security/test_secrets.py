"""Tests for Secrets Manager - Industrial-grade coverage.

Matches implementation in apps/backend/security/secrets.py.
"""

import os
import pytest
from datetime import datetime, timedelta
from unittest.mock import patch, mock_open
from backend.security.secrets import SecretsManager, SecretStatus

@pytest.fixture
def manager():
    return SecretsManager()

@pytest.mark.unit
class TestSecretsManager:
    """Tests for SecretsManager implementation."""

    def test_initialization(self, manager):
        """Test initialization of metadata from env."""
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-google-key"}):
            metadata = manager.initialize_from_env()
            
            assert "GOOGLE_API_KEY" in metadata
            assert metadata["GOOGLE_API_KEY"].status == SecretStatus.HEALTHY
            assert metadata["GOOGLE_API_KEY"].hash_prefix is not None
            assert manager.get_secret("GOOGLE_API_KEY") == "test-google-key"

    def test_missing_secret(self, manager):
        """Test handling of missing secrets."""
        with patch.dict(os.environ, {}, clear=True):
            metadata = manager.initialize_from_env()
            assert metadata["GOOGLE_API_KEY"].status == SecretStatus.MISSING
            assert manager.get_secret("GOOGLE_API_KEY") is None

    def test_check_rotation_status(self, manager):
        """Test rotation status alerting."""
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"}):
            manager.initialize_from_env()
            
            # Initially healthy
            alerts = manager.check_rotation_status()
            assert len(alerts) == 0
            
            # Simulate old rotation
            meta = manager._metadata["GOOGLE_API_KEY"]
            meta.last_rotated = datetime.utcnow() - timedelta(days=91)
            
            alerts = manager.check_rotation_status()
            assert len(alerts) == 1
            assert alerts[0]["severity"] == "CRITICAL"
            assert alerts[0]["secret"] == "GOOGLE_API_KEY"

    def test_validate_no_hardcoded_secrets(self, manager):
        """Test SAST scan for hardcoded secrets."""
        file_content = 'API_KEY = "hardcoded-value"\n'
        with patch("builtins.open", mock_open(read_data=file_content)):
            violations = manager.validate_no_hardcoded_secrets(["fake_path.py"])
            
            assert len(violations) == 1
            assert violations[0]["pattern"] == "API_KEY"
            assert violations[0]["severity"] == "CRITICAL"

    def test_get_health_report(self, manager):
        """Test generating health report."""
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"}):
            manager.initialize_from_env()
            report = manager.get_health_report()
            
            assert report["compliance_status"] == "COMPLIANT"
            assert "summary" in report
            assert "total_secrets" in report["summary"]

    def test_migrate_to_vault_placeholder(self, manager):
        """Test vault migration placeholder."""
        result = manager.migrate_to_vault_placeholder()
        assert result["status"] == "NOT_IMPLEMENTED"
        assert "steps" in result

@pytest.mark.unit
class TestPublicAPI:
    """Tests for global public functions in secrets.py."""

    def test_check_secrets_health_helper(self):
        """Test public check_secrets_health function."""
        with patch("backend.security.secrets.secrets_manager.get_health_report") as mock_report:
            from backend.security.secrets import check_secrets_health
            check_secrets_health()
            mock_report.assert_called_once()

    def test_validate_secrets_in_ci(self):
        """Test public validate_secrets_in_ci function."""
        with patch("backend.security.secrets.secrets_manager.validate_no_hardcoded_secrets") as mock_validate:
            from backend.security.secrets import validate_secrets_in_ci
            
            # Case: No violations
            mock_validate.return_value = []
            assert validate_secrets_in_ci(["path"]) is True
            
            # Case: Critical violation
            mock_validate.return_value = [{"severity": "CRITICAL", "file": "f.py", "line": 1, "message": "msg"}]
            assert validate_secrets_in_ci(["path"]) is False

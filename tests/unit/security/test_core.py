"""Consolidated Security Tests for BharatMarket AI.

Merges:
- test_security.py
- test_security_complete.py
- test_secrets.py (Security components)
"""
import pytest
import os
import json
from datetime import datetime, timedelta
from unittest.mock import MagicMock, AsyncMock, patch, mock_open
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.middleware.security import (
    SecurityHeadersMiddleware,
    AdversarialShieldMiddleware,
    SemanticFirewallMiddleware
)
from backend.security.secrets import SecretsManager, SecretStatus

@pytest.mark.unit
class TestSecurityMiddleware:
    """Tests for security middleware components and header enforcement."""

    def test_security_headers_enforcement(self):
        """Verify that SecurityHeadersMiddleware adds mandatory 2026 headers."""
        app = FastAPI()
        app.add_middleware(SecurityHeadersMiddleware)
        
        @app.get("/test")
        def route(): return {"ok": True}
        
        client = TestClient(app)
        response = client.get("/test")
        
        assert response.status_code == 200
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert "X-Frame-Options" in response.headers

    @pytest.mark.asyncio
    async def test_adversarial_shield_initialization(self):
        """Verify adversarial shield can be initialized with mock backend."""
        with patch("backend.domain.privacy.adversarial_shield.AdversarialShield"):
            app = AsyncMock()
            middleware = AdversarialShieldMiddleware(app)
            assert middleware.app == app

@pytest.mark.unit
class TestSecretsManager:
    """Industrial-grade coverage for secrets management and rotation."""

    @pytest.fixture
    def manager(self):
        return SecretsManager()

    def test_initialization_from_env(self, manager):
        """Should detect secrets presence and status from environment."""
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"}):
            metadata = manager.initialize_from_env()
            assert "GOOGLE_API_KEY" in metadata
            assert metadata["GOOGLE_API_KEY"].status == SecretStatus.HEALTHY

    def test_rotation_status_alerting(self, manager):
        """Should trigger alerts for stale secrets (90+ days)."""
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"}):
            manager.initialize_from_env()
            meta = manager._metadata["GOOGLE_API_KEY"]
            meta.last_rotated = datetime.utcnow() - timedelta(days=95)
            
            alerts = manager.check_rotation_status()
            assert len(alerts) == 1
            assert alerts[0]["severity"] == "CRITICAL"

    def test_hardcoded_secrets_scan(self, manager):
        """SAST logic: detect 'API_KEY = ' in files."""
        content = 'API_KEY = "dummy"\n'
        with patch("builtins.open", mock_open(read_data=content)):
            violations = manager.validate_no_hardcoded_secrets(["app.py"])
            assert len(violations) == 1
            assert violations[0]["pattern"] == "API_KEY"

@pytest.mark.unit
class TestSecurityIntegrity:
    """Integrity checks for the security module."""

    def test_module_structure(self):
        from backend.api.middleware import security
        assert hasattr(security, 'SecurityHeadersMiddleware')
        assert hasattr(security, 'AdversarialShieldMiddleware')

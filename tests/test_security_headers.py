"""Unit tests for SecurityHeadersMiddleware.

Verifies all security headers are correctly set.
"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.backend.api.middleware import SecurityHeadersMiddleware


class TestSecurityHeadersMiddleware:
    """Test suite for SecurityHeadersMiddleware."""
    
    @pytest.fixture
    def app(self):
        """Create test app with security middleware."""
        app = FastAPI()
        app.add_middleware(SecurityHeadersMiddleware)
        
        @app.get("/test")
        def test_endpoint():
            return {"message": "test"}
        
        return app
    
    @pytest.fixture
    def client(self, app):
        """Create test client."""
        return TestClient(app)
    
    def test_x_content_type_options(self, client):
        """Test X-Content-Type-Options header."""
        response = client.get("/test")
        
        assert response.status_code == 200
        assert response.headers["X-Content-Type-Options"] == "nosniff"
    
    def test_x_frame_options(self, client):
        """Test X-Frame-Options header."""
        response = client.get("/test")
        
        assert response.status_code == 200
        assert response.headers["X-Frame-Options"] == "DENY"
    
    def test_xss_protection(self, client):
        """Test X-XSS-Protection header."""
        response = client.get("/test")
        
        assert response.status_code == 200
        assert "X-XSS-Protection" in response.headers
        assert "1; mode=block" in response.headers["X-XSS-Protection"]
    
    def test_referrer_policy(self, client):
        """Test Referrer-Policy header."""
        response = client.get("/test")
        
        assert response.status_code == 200
        assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    
    def test_permissions_policy(self, client):
        """Test Permissions-Policy header."""
        response = client.get("/test")
        
        assert response.status_code == 200
        assert "Permissions-Policy" in response.headers
        policy = response.headers["Permissions-Policy"]
        assert "camera=()" in policy
        assert "microphone=()" in policy
        assert "geolocation=()" in policy
    
    def test_dns_prefetch_control(self, client):
        """Test X-DNS-Prefetch-Control header."""
        response = client.get("/test")
        
        assert response.status_code == 200
        assert response.headers["X-DNS-Prefetch-Control"] == "on"
    
    def test_server_header_removed(self, client):
        """Test server fingerprint headers are removed."""
        response = client.get("/test")
        
        assert response.status_code == 200
        assert "server" not in response.headers
        assert "x-powered-by" not in response.headers
    
    def test_all_security_headers_present(self, client):
        """Test all expected security headers are present."""
        response = client.get("/test")
        
        expected_headers = [
            "X-Content-Type-Options",
            "X-Frame-Options",
            "X-XSS-Protection",
            "Referrer-Policy",
            "Permissions-Policy",
            "X-DNS-Prefetch-Control",
        ]
        
        for header in expected_headers:
            assert header in response.headers, f"Missing header: {header}"

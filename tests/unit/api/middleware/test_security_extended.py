"""Tests for backend.api.middleware.security module.

Tests for security middleware components.
"""
import pytest
from unittest.mock import MagicMock, AsyncMock


@pytest.mark.unit
def test_security_middleware_imports():
    """Test that security middleware can be imported."""
    from backend.api.middleware import security
    
    assert security is not None


@pytest.mark.unit
def test_security_middleware_has_adversarial_shield():
    """Test that security module exposes AdversarialShieldMiddleware."""
    from backend.api.middleware.security import AdversarialShieldMiddleware
    
    assert AdversarialShieldMiddleware is not None


@pytest.mark.unit
def test_security_middleware_has_security_headers():
    """Test that security module exposes SecurityHeadersMiddleware."""
    from backend.api.middleware.security import SecurityHeadersMiddleware
    
    assert SecurityHeadersMiddleware is not None


@pytest.mark.unit
def test_security_middleware_has_semantic_firewall():
    """Test that security module exposes SemanticFirewallMiddleware."""
    from backend.api.middleware.security import SemanticFirewallMiddleware
    
    assert SemanticFirewallMiddleware is not None


@pytest.mark.unit
def test_security_headers_middleware_init():
    """Test SecurityHeadersMiddleware initialization."""
    from backend.api.middleware.security import SecurityHeadersMiddleware
    
    app = MagicMock()
    middleware = SecurityHeadersMiddleware(app)
    
    assert middleware.app == app


@pytest.mark.unit
def test_security_headers_middleware_adds_headers():
    """Test SecurityHeadersMiddleware adds security headers."""
    from backend.api.middleware.security import SecurityHeadersMiddleware
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    
    app = FastAPI()
    app.add_middleware(SecurityHeadersMiddleware)
    
    @app.get("/api/test")
    def read_test():
        return {"status": "ok"}
        
    client = TestClient(app)
    response = client.get("/api/test")
    
    assert response.status_code == 200
    assert "X-Content-Type-Options" in response.headers
    assert response.headers["X-Content-Type-Options"] == "nosniff"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_security_headers_middleware_non_http():
    """Test SecurityHeadersMiddleware passes through non-HTTP scopes."""
    from backend.api.middleware.security import SecurityHeadersMiddleware
    
    app = AsyncMock()
    middleware = SecurityHeadersMiddleware(app)
    
    scope = {"type": "websocket"}
    receive = AsyncMock()
    send = AsyncMock()
    
    await middleware(scope, receive, send)
    app.assert_called_once()


@pytest.mark.unit
def test_adversarial_shield_middleware_init():
    """Test AdversarialShieldMiddleware initialization."""
    from backend.api.middleware.security import AdversarialShieldMiddleware
    
    app = MagicMock()
    middleware = AdversarialShieldMiddleware(app)
    
    assert middleware.app == app


@pytest.mark.unit
@pytest.mark.asyncio
async def test_adversarial_shield_middleware_non_http():
    """Test AdversarialShieldMiddleware passes through non-HTTP scopes."""
    from backend.api.middleware.security import AdversarialShieldMiddleware
    
    app = AsyncMock()
    middleware = AdversarialShieldMiddleware(app)
    
    scope = {"type": "websocket"}
    receive = AsyncMock()
    send = AsyncMock()
    
    await middleware(scope, receive, send)
    app.assert_called_once()


@pytest.mark.unit
def test_semantic_firewall_middleware_init():
    """Test SemanticFirewallMiddleware initialization."""
    from backend.api.middleware.security import SemanticFirewallMiddleware
    
    app = MagicMock()
    middleware = SemanticFirewallMiddleware(app)
    
    assert middleware.app == app


@pytest.mark.unit
@pytest.mark.asyncio
async def test_semantic_firewall_middleware_non_http():
    """Test SemanticFirewallMiddleware passes through non-HTTP scopes."""
    from backend.api.middleware.security import SemanticFirewallMiddleware
    
    app = AsyncMock()
    middleware = SemanticFirewallMiddleware(app)
    
    scope = {"type": "websocket"}
    receive = AsyncMock()
    send = AsyncMock()
    
    await middleware(scope, receive, send)
    app.assert_called_once()

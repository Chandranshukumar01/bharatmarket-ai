"""
Health Routes Unit Tests  
B-004: Coverage increase for health endpoints

Tests:
- /health/live (liveness probe)
- /health/ready (readiness probe with dependencies)
- /ping (alternative health path)
- Response format and headers
"""

import pytest
import time
from unittest.mock import Mock, patch, AsyncMock
from fastapi.testclient import TestClient

from apps.backend.api.main import app


class TestHealthLive:
    """Test /health/live liveness probe."""

    @pytest.fixture
    def client(self):
        """Test client."""
        return TestClient(app)

    def test_liveness_probe_success(self, client):
        """
        BEHAVIOR_ID: INT_API_210
        BEHAVIOR: BEHAVIOR_ID: INT_API_138
        """
        # Act
        response = client.get("/health/live")
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "alive"
        assert "timestamp" in data

    def test_liveness_probe_head_request(self, client):
        """
        BEHAVIOR_ID: INT_API_211
        BEHAVIOR: BEHAVIOR_ID: INT_API_139
        """
        # Act
        response = client.head("/health/live")
        
        # Assert
        assert response.status_code == 200


class TestHealthReady:
    """Test /health/ready readiness probe."""

    @pytest.fixture
    def client(self):
        """Test client."""
        return TestClient(app)

    def test_readiness_probe_with_healthy_deps(self, client):
        """
        BEHAVIOR_ID: INT_API_212
        BEHAVIOR: BEHAVIOR_ID: INT_API_140
        """
        # Arrange - mock healthy dependencies
        with patch('apps.backend.api.main._check_redis', return_value="ok"), \
             patch('apps.backend.api.main._check_neo4j', return_value="ok"), \
             patch('apps.backend.api.main._check_postgres', return_value="ok"):
            
            # Act
            response = client.get("/health/ready")
            
            # Assert
            assert response.status_code == 200
            assert response.json()["status"] == "healthy"

    def test_readiness_probe_response_format(self, client):
        """
        BEHAVIOR_ID: INT_API_213
        BEHAVIOR: BEHAVIOR_ID: INT_API_141
        """
        # 2026 Fix: Mock dependencies to ensure consistent response
        with patch('apps.backend.api.main._check_redis', return_value="ok"), \
             patch('apps.backend.api.main._check_neo4j', return_value="not_configured"), \
             patch('apps.backend.api.main._check_postgres', return_value="ok"):
            
            response = client.get("/health/ready")
            
            assert response.status_code == 200
            data = response.json()
            assert "status" in data
            assert "dependencies" in data
            assert data["dependencies"]["redis"] == "ok"
            assert data["dependencies"]["postgres"] == "ok"
            # Since neo4j is not_configured, simulation_mode will be True
            assert data["simulation_mode"] is True


class TestHealthRoot:
    """Test /health root endpoint."""

    @pytest.fixture
    def client(self):
        """Test client."""
        return TestClient(app)

    def test_health_root_success(self, client):
        """
        BEHAVIOR_ID: INT_API_214
        BEHAVIOR: BEHAVIOR_ID: INT_API_142
        """
        # Act
        response = client.get("/health/")
        
        # Assert
        assert response.status_code == 200
        assert response.json()["status"] == "running"


class TestPingAlternative:
    """Test /ping as alternative health path."""

    @pytest.fixture
    def client(self):
        """Test client."""
        return TestClient(app)

    def test_ping_root(self, client):
        """
        BEHAVIOR_ID: INT_API_215
        BEHAVIOR: BEHAVIOR_ID: INT_API_143
        """
        # Act
        response = client.get("/ping")
        
        # Assert
        assert response.status_code == 200
        assert response.json()["ping"] == "pong"


class TestMetricsCustom:
    """Test /metrics/custom endpoint."""

    @pytest.fixture
    def client(self):
        """Test client."""
        return TestClient(app)

    def test_metrics_custom_requires_auth(self, client):
        """
        BEHAVIOR_ID: INT_API_216
        BEHAVIOR: BEHAVIOR_ID: INT_API_144
        """
        # Act - no auth header
        # The /health/metrics/custom endpoint in health_app enforces auth
        response = client.get("/health/metrics/custom")
        
        # Assert - should require bearer token
        assert response.status_code == 401


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v"])

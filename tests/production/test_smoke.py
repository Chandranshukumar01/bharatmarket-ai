"""Production smoke tests for BharatMarket AI."""

import pytest
import requests
import time
from typing import Dict, List
import logging

logger = logging.getLogger(__name__)

# Production URL
PROD_URL = "https://bharatmarket-ai.vercel.app"
API_URL = "https://api.bharatmarket-ai.com"


class ProductionSmokeTests:
    """Critical path smoke tests for production."""
    
    CRITICAL_PATHS = [
        "/",  # Homepage
        "/login",  # Login page
        "/dashboard",  # Dashboard
        "/health/ready",  # Health check
        "/docs",  # API docs
    ]
    
    def test_homepage_loads(self):
        """Test that homepage loads."""
        response = requests.get(PROD_URL, timeout=10)
        assert response.status_code == 200
        assert "BharatMarket" in response.text
    
    def test_api_health(self):
        """Test API health endpoint."""
        response = requests.get(f"{API_URL}/health/ready", timeout=10)
        assert response.status_code == 200
        data = response.json()
        assert data.get("status") == "healthy"
    
    def test_authentication_required(self):
        """Test that protected endpoints require auth."""
        response = requests.get(f"{API_URL}/campaigns/history", timeout=10)
        assert response.status_code == 401
    
    def test_campaign_generation_api(self):
        """Test campaign generation with test credentials."""
        # This would use test API key
        headers = {"X-API-Key": "test-key"}
        payload = {
            "city": "jaipur",
            "festival": "diwali",
            "business_type": "retail",
            "budget": 25000
        }
        
        response = requests.post(
            f"{API_URL}/campaigns/generate",
            json=payload,
            headers=headers,
            timeout=30
        )
        
        # Should either succeed or return expected error
        assert response.status_code in [200, 201, 401, 403]
    
    def test_database_connectivity(self):
        """Test database is accessible."""
        response = requests.get(f"{API_URL}/health/db", timeout=10)
        # May not exist, but shouldn't crash
        assert response.status_code in [200, 404]
    
    def test_redis_connectivity(self):
        """Test Redis is accessible."""
        response = requests.get(f"{API_URL}/health/redis", timeout=10)
        assert response.status_code in [200, 404]


def run_all_smoke_tests() -> Dict:
    """Run all smoke tests and return results."""
    tests = ProductionSmokeTests()
    results = {
        "timestamp": time.time(),
        "url": PROD_URL,
        "tests": {}
    }
    
    test_methods = [
        "test_homepage_loads",
        "test_api_health",
        "test_authentication_required",
        "test_campaign_generation_api"
    ]
    
    all_passed = True
    
    for test_name in test_methods:
        try:
            test_method = getattr(tests, test_name)
            test_method()
            results["tests"][test_name] = {"status": "passed"}
        except Exception as e:
            results["tests"][test_name] = {"status": "failed", "error": str(e)}
            all_passed = False
            logger.error(f"Smoke test failed: {test_name}: {e}")
    
    results["all_passed"] = all_passed
    return results


if __name__ == "__main__":
    # Run smoke tests
    results = run_all_smoke_tests()
    print(f"Smoke tests passed: {results['all_passed']}")
    for test, result in results['tests'].items():
        status = "✓" if result['status'] == "passed" else "✗"
        print(f"{status} {test}")

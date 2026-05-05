#!/usr/bin/env python3
"""
Diagnose why /health/ready returns 503.

The endpoint EXISTS (returns 503, not 404).
The issue: Postgres/Redis/Neo4j aren't connected.

Run: python scripts/diagnose_health_503.py
"""

import asyncio
import os
import sys
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Set test environment to bypass some checks
os.environ["TEST_MODE"] = "true"

from apps.backend.api.main import health_app
from fastapi.testclient import TestClient


def diagnose():
    client = TestClient(health_app)
    
    print("=" * 60)
    print("HEALTH ENDPOINT DIAGNOSTIC")
    print("=" * 60)
    print()
    
    # Test each endpoint
    endpoints = [
        ("/", "Root health"),
        ("/live", "Liveness"),
        ("/ready", "Readiness (checks dependencies)"),
    ]
    
    for path, desc in endpoints:
        response = client.get(path)
        status = "✅" if response.status_code == 200 else f"❌ {response.status_code}"
        print(f"{path:<15} {status} - {desc}")
        
        if response.status_code != 200:
            try:
                detail = response.json()
                print(f"  Details: {detail}")
            except:
                print(f"  Response: {response.text[:200]}")
        print()
    
    # Check environment
    print("-" * 60)
    print("ENVIRONMENT CHECK:")
    print("-" * 60)
    
    from apps.backend.core.config import settings
    
    checks = {
        "TEST_MODE": os.getenv("TEST_MODE", "NOT SET"),
        "DATABASE_URL": "Set" if settings.database_url else "NOT SET",
        "REDIS_URL": os.getenv("REDIS_URL", "NOT SET"),
        "NEO4J_URI": os.getenv("NEO4J_URI", "NOT SET"),
    }
    
    for key, value in checks.items():
        status = "✅" if value not in ["NOT SET", None, ""] else "❌"
        print(f"{key:<20} {status} {value}")
    
    print()
    print("=" * 60)
    print("ANALYSIS:")
    print("=" * 60)
    
    # Check if running with uvicorn
    import sys
    if "uvicorn" in sys.argv[0] or "uvicorn" in str(sys.modules.get("__main__", {})):
        print("✅ Running with uvicorn")
    else:
        print("ℹ️  Not running via uvicorn (test client mode)")
    
    # Check Docker services
    print()
    print("To fix 503 errors when running locally with Docker:")
    print()
    print("1. Ensure Docker services are running:")
    print("   docker-compose -f docker-compose.integration.yml up -d postgres redis neo4j")
    print()
    print("2. Set environment variables:")
    print("   $env:DATABASE_URL=\"postgresql://postgres:testpassword@localhost:5432/bharatmarket_test\"")
    print("   $env:REDIS_URL=\"redis://localhost:6379\"")
    print("   $env:NEO4J_URI=\"bolt://localhost:7687\"")
    print("   $env:NEO4J_USER=\"neo4j\"")
    print("   $env:NEO4J_PASSWORD=\"testpassword\"")
    print()
    print("3. Run uvicorn:")
    print("   uvicorn apps.backend.api.main:app --host 0.0.0.0 --port 8000 --reload")
    print()
    print("4. Test:")
    print("   curl http://localhost:8000/health/ready")
    print()


if __name__ == "__main__":
    diagnose()

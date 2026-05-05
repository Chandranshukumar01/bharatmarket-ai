#!/usr/bin/env python3
"""
Production-grade FastAPI startup script.

Centralizes all environment setup.
Uses proper module imports (no sys.path hacks).

Usage:
    python -m run              # Development with reload
    python -m run --prod       # Production mode
    python -m run --test       # Test mode (TEST_MODE=true)

Note: Run with 'python -m' for proper module resolution.
"""

import os
import sys

# Use factory pattern to ensure consistent app instance
print("[OK] Verifying imports...")
try:
    from apps.backend.api.factory import create_app
    app = create_app()  # Factory ensures single instance
    route_count = len([r for r in app.routes if hasattr(r, 'path')])
    print(f"[OK] App loaded with {route_count} routes (factory pattern)")
except Exception as e:
    print(f"[ERR] Import failed: {e}")
    sys.exit(1)

# Environment setup
def setup_environment(mode="dev"):
    """Set environment variables based on mode."""
    
    # Always set these
    os.environ.setdefault("TZ", "UTC")
    
    if mode == "test":
        os.environ["TEST_MODE"] = "true"
        os.environ["ENVIRONMENT"] = "test"
        # Use test database
        os.environ.setdefault(
            "DATABASE_URL", 
            "postgresql://postgres:testpassword@localhost:5432/bharatmarket_test"
        )
        os.environ.setdefault("REDIS_URL", "redis://localhost:6379")
        os.environ.setdefault("NEO4J_URI", "bolt://localhost:7687")
        os.environ.setdefault("NEO4J_USER", "neo4j")
        os.environ.setdefault("NEO4J_PASSWORD", "testpassword")
        
    elif mode == "prod":
        os.environ["ENVIRONMENT"] = "production"
        # Don't set defaults - require explicit prod config
        
    else:  # dev
        os.environ["ENVIRONMENT"] = "development"
        os.environ.setdefault("TEST_MODE", "true")
        os.environ.setdefault(
            "DATABASE_URL",
            "postgresql://postgres:testpassword@localhost:5432/bharatmarket_test"
        )
        os.environ.setdefault("REDIS_URL", "redis://localhost:6379")


def main():
    import uvicorn
    
    # Parse args
    mode = "dev"
    if "--prod" in sys.argv:
        mode = "prod"
    elif "--test" in sys.argv:
        mode = "test"
    
    setup_environment(mode)
    
    print(f"[OK] Environment: {mode.upper()}")
    print(f"[OK] TEST_MODE: {os.getenv('TEST_MODE', 'false')}")
    print(f"[OK] DATABASE_URL: {'Set' if os.getenv('DATABASE_URL') else 'NOT SET'}")
    print()
    
    # Uvicorn config - use factory pattern for consistent app instance
    # This ensures TestClient and Uvicorn use the same app
    uvicorn_config = {
        "app": "apps.backend.api.factory:create_app",  # Use factory callable
        "host": "0.0.0.0",
        "port": 8000,
        "reload": mode == "dev",
        "log_level": "info",
    }
    
    if mode == "prod":
        uvicorn_config.update({
            "workers": 4,
            "reload": False,
            "log_level": "warning",
        })
    
    print(f"[START] Starting uvicorn...")
    print(f"   Host: {uvicorn_config['host']}:{uvicorn_config['port']}")
    print(f"   Reload: {uvicorn_config['reload']}")
    print()
    print(f"   Test endpoints:")
    print(f"   - http://localhost:8000/health/live")
    print(f"   - http://localhost:8000/health/ready")
    print(f"   - http://localhost:8000/docs")
    print()
    
    uvicorn.run(**uvicorn_config)


if __name__ == "__main__":
    main()

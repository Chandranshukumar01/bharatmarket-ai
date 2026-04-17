"""Trace import chain for campaign test."""
import os
import sys
import time

os.environ["TEST_MODE"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"

print(f"[{time.time():.3f}] Starting import trace...")

# Step 1: Import infrastructure fixtures
print(f"[{time.time():.3f}] Importing infrastructure fixtures...")
from tests.infrastructure.db_isolation import db_session, isolated_db_engine
print(f"[{time.time():.3f}] Infrastructure fixtures imported OK")

# Step 2: Import test_app
print(f"[{time.time():.3f}] Importing test_app...")
from tests.infrastructure.test_app import test_app
print(f"[{time.time():.3f}] test_app imported OK: {type(test_app)}")

# Step 3: Import httpx and test client creation
print(f"[{time.time():.3f}] Importing httpx...")
import httpx
print(f"[{time.time():.3f}] httpx imported OK")

print(f"[{time.time():.3f}] All imports successful!")

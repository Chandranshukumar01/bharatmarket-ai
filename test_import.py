"""Minimal test to trace import hang."""
import os
import sys
import time

# Set test mode BEFORE any imports
os.environ["TEST_MODE"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"

print(f"[{time.time():.3f}] Starting import test...")

# Test 1: Just settings
print(f"[{time.time():.3f}] Importing settings...")
from config.settings import get_settings
print(f"[{time.time():.3f}] Settings imported OK")

# Test 2: Get settings
print(f"[{time.time():.3f}] Calling get_settings()...")
settings = get_settings()
print(f"[{time.time():.3f}] get_settings() returned OK")

# Test 3: Import main module
print(f"[{time.time():.3f}] Importing backend.api.main...")
import backend.api.main
print(f"[{time.time():.3f}] backend.api.main imported OK")

# Test 4: Access app
print(f"[{time.time():.3f}] Accessing app...")
app = backend.api.main.app
print(f"[{time.time():.3f}] Got app: {type(app)}")

print(f"[{time.time():.3f}] All imports successful!")

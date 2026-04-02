"""Test to isolate infrastructure fixture hang."""
import os
import sys

# Set TEST_MODE before any imports
os.environ["TEST_MODE"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"

print("[TEST] Starting infrastructure fixture import test...")

print("[TEST] Importing pytest...")
import pytest

print("[TEST] Importing infrastructure fixtures...")
from tests.infrastructure.db_isolation import db_session, isolated_db_engine

print("[TEST] Infrastructure fixtures imported successfully!")
print("[TEST] All imports successful - no hang detected")

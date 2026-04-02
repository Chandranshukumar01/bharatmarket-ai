"""Test importing session_unified."""
import os
import sys

os.environ["TEST_MODE"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"

print("[TEST] Importing backend.db.session_unified...")
from backend.db.session_unified import get_db_session
print("[TEST] session_unified imported successfully!")

print("[TEST] Importing backend.api.main...")
from backend.api.main import app
print("[TEST] main imported successfully!")

print("[TEST] All imports successful!")

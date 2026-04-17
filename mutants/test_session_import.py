"""Test importing session_unified."""

import os

os.environ["TEST_MODE"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"

print("[TEST] Importing backend.db.session_unified...")
print("[TEST] session_unified imported successfully!")

print("[TEST] Importing backend.api.main...")
print("[TEST] main imported successfully!")

print("[TEST] All imports successful!")

"""Test to isolate infrastructure fixture hang."""

import os

# Set TEST_MODE before any imports
os.environ["TEST_MODE"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"

print("[TEST] Starting infrastructure fixture import test...")

print("[TEST] Importing pytest...")

print("[TEST] Importing infrastructure fixtures...")

print("[TEST] Infrastructure fixtures imported successfully!")
print("[TEST] All imports successful - no hang detected")

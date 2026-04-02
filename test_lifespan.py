"""Test lifespan execution."""
import os
import sys
import time
import asyncio

# Set test mode BEFORE any imports
os.environ["TEST_MODE"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"

print(f"[{time.time():.3f}] Starting lifespan test...")

from backend.api.main import app

print(f"[{time.time():.3f}] App imported, creating test client...")

# Use httpx with ASGITransport
import httpx

async def test_lifespan():
    print(f"[{time.time():.3f}] Entering client context...")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app),
        base_url="http://testserver"
    ) as client:
        print(f"[{time.time():.3f}] Client created, making request...")
        response = await client.get("/health/live")
        print(f"[{time.time():.3f}] Response: {response.status_code}")
    print(f"[{time.time():.3f}] Client exited")

# Run the async test
try:
    asyncio.run(test_lifespan())
except Exception as e:
    print(f"[{time.time():.3f}] ERROR: {e}")
    import traceback
    traceback.print_exc()

print(f"[{time.time():.3f}] Test completed!")

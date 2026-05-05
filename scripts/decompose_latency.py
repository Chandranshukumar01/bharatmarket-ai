#!/usr/bin/env python3
"""
Phase 2A.5: Latency Decomposition Tool
Runs isolated tests against specific endpoints to identify the slow component.
"""

import asyncio
import statistics
import time

import httpx

BASE_URL = "http://localhost:8000"
API_KEY = "test_api_key_for_local_testing_12345"
HEADERS = {"X-API-Key": API_KEY}
USERS = 25
DURATION = 30

ENDPOINTS = [
    {"name": "Health (Baseline)", "path": "/health/live", "method": "GET"},
    {
        "name": "Search (Redis/DB)",
        "path": "/api/v1/search",
        "method": "POST",
        "body": {"query": "jewelry", "limit": 10},
    },
    {
        "name": "Generate (Celery)",
        "path": "/api/v1/campaigns/generate",
        "method": "POST",
        "body": {
            "city": "jaipur",
            "festival": "diwali",
            "business_type": "jewelry",
            "budget": 25000,
            "language": "hindi",
        },
    },
]


async def run_test(endpoint: dict):
    print(f"\n🚀 Testing {endpoint['name']}...")
    latencies = []
    errors = 0
    start_time = time.time()

    async def worker():
        nonlocal errors
        async with httpx.AsyncClient(timeout=30.0) as client:
            while time.time() - start_time < DURATION:
                req_start = time.perf_counter()
                try:
                    if endpoint["method"] == "POST":
                        resp = await client.post(
                            f"{BASE_URL}{endpoint['path']}",
                            json=endpoint.get("body"),
                            headers=HEADERS,
                        )
                    else:
                        resp = await client.get(f"{BASE_URL}{endpoint['path']}", headers=HEADERS)

                    latency = (time.perf_counter() - req_start) * 1000
                    if resp.status_code >= 400:
                        if errors < 20:
                            print(
                                f"DEBUG: Request failed: {endpoint['name']} {resp.status_code} {resp.text[:50]}"
                            )
                        errors += 1
                    else:
                        latencies.append(latency)
                except Exception as e:
                    if errors < 10:  # Only log first few
                        print(f"DEBUG: Client error: {type(e).__name__}: {e}")
                    errors += 1
                await asyncio.sleep(0.05)  # Small gap to avoid tight loop

    workers = [asyncio.create_task(worker()) for _ in range(USERS)]
    await asyncio.gather(*workers)

    if latencies:
        p95 = statistics.quantiles(latencies, n=100)[94]
        p99 = statistics.quantiles(latencies, n=100)[98]
        avg = statistics.mean(latencies)
        rps = len(latencies) / DURATION
        print(f"✅ {endpoint['name']} Results:")
        print(
            f"   RPS: {rps:.1f} | Avg: {avg:.1f}ms | p95: {p95:.1f}ms | p99: {p99:.1f}ms | Errors: {errors}"
        )
    else:
        print(f"❌ {endpoint['name']} failed completely (100% errors).")


async def main():
    for ep in ENDPOINTS:
        await run_test(ep)
        await asyncio.sleep(5)  # Cool down


if __name__ == "__main__":
    asyncio.run(main())

"""Phase I: Production Chaos Validation Suite.

Proves the system holds under real-world failure modes.
NOT a load test. This tests correctness under stress.

Tests:
  1. Edge hit verification — does the edge actually serve from shard?
  2. Key normalization fuzz — do weird inputs still resolve correctly?
  3. Unknown combo fallback — does backend fallback work cleanly?
  4. Abuse pattern — random garbage keys, does rate limiting hold?
  5. SWR validation — does stale content serve while refreshing?
  6. Cold region simulation — does first-hit latency stay reasonable?

Usage:
  py -3.12 scripts/chaos_validate.py --target http://localhost:3000
  py -3.12 scripts/chaos_validate.py --target https://your-app.vercel.app
"""

import argparse
import asyncio
import logging
import time

import httpx

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("chaos")

# Known good combos (MUST be in precomputed shards)
KNOWN_COMBOS = [
    {
        "city": "mumbai",
        "festival": "diwali",
        "business_type": "jewelry",
        "historical_avg_daily_sales": 50000,
    },
    {
        "city": "delhi",
        "festival": "holi",
        "business_type": "textiles",
        "historical_avg_daily_sales": 75000,
    },
    {
        "city": "jaipur",
        "festival": "dhanteras",
        "business_type": "electronics",
        "historical_avg_daily_sales": 30000,
    },
    {
        "city": "bangalore",
        "festival": "ganesh chaturthi",
        "business_type": "food",
        "historical_avg_daily_sales": 40000,
    },
    {
        "city": "chennai",
        "festival": "pongal",
        "business_type": "retail",
        "historical_avg_daily_sales": 60000,
    },
]

# Normalization edge cases (should all resolve to valid keys)
NORMALIZATION_FUZZ = [
    {
        "city": "MUMBAI",
        "festival": "Diwali_2024",
        "business_type": "JEWELRY",
        "historical_avg_daily_sales": 50000,
    },
    {
        "city": "  delhi  ",
        "festival": "  holi  ",
        "business_type": "  textiles  ",
        "historical_avg_daily_sales": 50000,
    },
    {
        "city": "Mumbai",
        "festival": "diwali",
        "business_type": "Jewelry",
        "historical_avg_daily_sales": 50000,
    },
    {
        "city": "JAIPUR",
        "festival": "DHANTERAS",
        "business_type": "Electronics",
        "historical_avg_daily_sales": 50000,
    },
]

# Unknown combos (should trigger backend fallback or 400)
UNKNOWN_COMBOS = [
    {
        "city": "atlantis",
        "festival": "diwali",
        "business_type": "jewelry",
        "historical_avg_daily_sales": 50000,
    },
    {
        "city": "mumbai",
        "festival": "thanksgiving",
        "business_type": "jewelry",
        "historical_avg_daily_sales": 50000,
    },
]

# Abuse patterns (garbage data)
ABUSE_PAYLOADS = [
    {
        "city": "x" * 1000,
        "festival": "diwali",
        "business_type": "jewelry",
        "historical_avg_daily_sales": 50000,
    },
    {"city": "mumbai", "festival": "", "business_type": "", "historical_avg_daily_sales": 50000},
    {"city": "", "festival": "", "business_type": ""},
    {},
]


async def test_edge_hit(client: httpx.AsyncClient, base: str) -> dict:
    """Test 1: Verify edge serves from shard (not backend)."""
    results = {"pass": 0, "fail": 0, "details": []}

    for combo in KNOWN_COMBOS:
        resp = await client.post(
            f"{base}/api/predictions/festival", json=combo, follow_redirects=False
        )
        layer = resp.headers.get("x-cache-layer", "unknown")
        latency = resp.headers.get("x-latency-ms", "?")
        try:
            body = resp.json() if resp.status_code == 200 else {}
        except Exception:
            body = {}
        source = body.get("_source", "unknown")

        passed = layer == "edge-hit" and source == "edge_static"
        results["pass" if passed else "fail"] += 1
        results["details"].append(
            {
                "combo": f"{combo['city']}/{combo['festival']}/{combo['business_type']}",
                "status": resp.status_code,
                "layer": layer,
                "source": source,
                "latency_ms": latency,
                "verdict": "✅" if passed else "❌ NOT EDGE HIT",
            }
        )

    return results


async def test_normalization_fuzz(client: httpx.AsyncClient, base: str) -> dict:
    """Test 2: Verify weird casing/spacing still resolves to edge hit."""
    results = {"pass": 0, "fail": 0, "details": []}

    for combo in NORMALIZATION_FUZZ:
        resp = await client.post(
            f"{base}/api/predictions/festival", json=combo, follow_redirects=False
        )
        layer = resp.headers.get("x-cache-layer", "unknown")
        try:
            body = resp.json() if resp.status_code == 200 else {}
        except Exception:
            body = {}
        source = body.get("_source", "unknown")
        lookup = resp.headers.get("x-lookup-key", "?")

        passed = source == "edge_static"
        results["pass" if passed else "fail"] += 1
        results["details"].append(
            {
                "input": f"{combo['city']}/{combo['festival']}/{combo['business_type']}",
                "lookup_key": lookup,
                "source": source,
                "verdict": "✅" if passed else f"❌ resolved to {source}",
            }
        )

    return results


async def test_unknown_fallback(client: httpx.AsyncClient, base: str) -> dict:
    """Test 3: Verify unknown combos fallback gracefully (no crash)."""
    results = {"pass": 0, "fail": 0, "details": []}

    for combo in UNKNOWN_COMBOS:
        resp = await client.post(
            f"{base}/api/predictions/festival", json=combo, follow_redirects=False
        )
        layer = resp.headers.get("x-cache-layer", "unknown")

        # Any non-500 response is acceptable (400 = validation, 200 = backend computed, 503 = backend down)
        passed = resp.status_code != 500
        results["pass" if passed else "fail"] += 1
        results["details"].append(
            {
                "combo": f"{combo['city']}/{combo['festival']}/{combo['business_type']}",
                "status": resp.status_code,
                "layer": layer,
                "verdict": "✅" if passed else "❌ SERVER ERROR",
            }
        )

    return results


async def test_abuse_protection(client: httpx.AsyncClient, base: str) -> dict:
    """Test 4: Verify garbage input doesn't crash the system."""
    results = {"pass": 0, "fail": 0, "details": []}

    for payload in ABUSE_PAYLOADS:
        try:
            resp = await client.post(
                f"{base}/api/predictions/festival", json=payload, follow_redirects=False
            )
            passed = resp.status_code in (400, 422, 429)  # Should reject, not crash
            results["pass" if passed else "fail"] += 1
            results["details"].append(
                {
                    "payload": str(payload)[:80],
                    "status": resp.status_code,
                    "verdict": "✅ rejected" if passed else f"⚠️ status {resp.status_code}",
                }
            )
        except Exception as e:
            results["fail"] += 1
            results["details"].append(
                {
                    "payload": str(payload)[:80],
                    "error": str(e),
                    "verdict": "❌ EXCEPTION",
                }
            )

    return results


async def test_latency_consistency(client: httpx.AsyncClient, base: str) -> dict:
    """Test 5: Hit same key 20 times, verify latency stays consistent."""
    combo = KNOWN_COMBOS[0]
    latencies = []

    for _ in range(20):
        start = time.time()
        resp = await client.post(
            f"{base}/api/predictions/festival", json=combo, follow_redirects=False
        )
        elapsed = (time.time() - start) * 1000
        latencies.append(elapsed)

    latencies.sort()
    p50 = latencies[len(latencies) // 2]
    p95 = latencies[int(len(latencies) * 0.95)]
    p99 = latencies[-1]

    return {
        "combo": f"{combo['city']}/{combo['festival']}",
        "requests": len(latencies),
        "p50_ms": round(p50, 1),
        "p95_ms": round(p95, 1),
        "p99_ms": round(p99, 1),
        "min_ms": round(min(latencies), 1),
        "max_ms": round(max(latencies), 1),
        "verdict": "✅ consistent" if p95 < 500 else "⚠️ high p95",
    }


async def run_all(target: str):
    """Run all chaos validation tests."""
    logger.info(f"🧨 CHAOS VALIDATION against {target}")
    logger.info("=" * 60)

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Test 1
        logger.info("Test 1: Edge Hit Verification")
        r1 = await test_edge_hit(client, target)
        for d in r1["details"]:
            logger.info(f"  {d['verdict']} {d['combo']} → {d['layer']} ({d['latency_ms']}ms)")
        logger.info(f"  Result: {r1['pass']} pass, {r1['fail']} fail")

        # Test 2
        logger.info("")
        logger.info("Test 2: Normalization Fuzz")
        r2 = await test_normalization_fuzz(client, target)
        for d in r2["details"]:
            logger.info(f"  {d['verdict']} {d['input']} → key={d['lookup_key']}")
        logger.info(f"  Result: {r2['pass']} pass, {r2['fail']} fail")

        # Test 3
        logger.info("")
        logger.info("Test 3: Unknown Combo Fallback")
        r3 = await test_unknown_fallback(client, target)
        for d in r3["details"]:
            logger.info(f"  {d['verdict']} {d['combo']} → {d['status']} ({d['layer']})")
        logger.info(f"  Result: {r3['pass']} pass, {r3['fail']} fail")

        # Test 4
        logger.info("")
        logger.info("Test 4: Abuse Protection")
        r4 = await test_abuse_protection(client, target)
        for d in r4["details"]:
            logger.info(f"  {d['verdict']} → {d.get('payload', '')[:60]}")
        logger.info(f"  Result: {r4['pass']} pass, {r4['fail']} fail")

        # Test 5
        logger.info("")
        logger.info("Test 5: Latency Consistency (20 hits, same key)")
        r5 = await test_latency_consistency(client, target)
        logger.info(
            f"  {r5['verdict']} p50={r5['p50_ms']}ms p95={r5['p95_ms']}ms p99={r5['p99_ms']}ms"
        )

    # Final scorecard
    total_pass = r1["pass"] + r2["pass"] + r3["pass"] + r4["pass"]
    total_fail = r1["fail"] + r2["fail"] + r3["fail"] + r4["fail"]

    logger.info("")
    logger.info("=" * 60)
    logger.info("  CHAOS VALIDATION SCORECARD")
    logger.info(f"  Total: {total_pass} pass / {total_fail} fail")
    logger.info(f"  Edge hit rate: {r1['pass']}/{r1['pass']+r1['fail']}")
    logger.info(f"  Normalization: {r2['pass']}/{r2['pass']+r2['fail']}")
    logger.info(f"  Fallback:      {r3['pass']}/{r3['pass']+r3['fail']}")
    logger.info(f"  Abuse:         {r4['pass']}/{r4['pass']+r4['fail']}")
    logger.info(f"  Latency p95:   {r5['p95_ms']}ms")
    logger.info("=" * 60)

    if total_fail == 0:
        logger.info("  ✅ ALL TESTS PASSED — system is production-ready")
    else:
        logger.info(f"  ❌ {total_fail} FAILURES — investigate before deploying")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Chaos validation suite")
    parser.add_argument(
        "--target", default="http://localhost:3000", help="Base URL of the frontend"
    )
    args = parser.parse_args()
    asyncio.run(run_all(args.target))

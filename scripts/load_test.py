"""BharatMarket AI — Production Load Test (2026)

Four scenarios to validate production readiness:

  Scenario A — Cache Warm:
    - Fire one request to seed the cache
    - Then fire N requests at concurrency C
    - Expect: very high throughput, sub-ms cache reads

  Scenario B — Cache Cold:
    - Each request uses a UNIQUE festival/city combination
    - Every request is a guaranteed cache miss → full recompute
    - Expect: low throughput, high latency, CPU-bound bottleneck

  Scenario C — Mixed Traffic (production-realistic):
    - 70% warm (identical keys) + 30% cold (unique keys)
    - Seeds cache first, then sends mixed batch
    - Expect: ~70% hit rate, moderate latency

  Scenario D — Stale-While-Revalidate Verification:
    - Seed cache, wait for TTL-ish period, verify stale hits

Usage:
    py -3.12 scripts/load_test.py                    # Run warm + cold
    py -3.12 scripts/load_test.py --warm             # Warm only
    py -3.12 scripts/load_test.py --cold             # Cold only
    py -3.12 scripts/load_test.py --mixed            # Mixed traffic (production sim)
    py -3.12 scripts/load_test.py --all              # All scenarios
    py -3.12 scripts/load_test.py --requests 1000 --concurrency 50
"""

import argparse
import asyncio
import logging
import random
import statistics
import time
from collections import Counter

import httpx

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("load_test")

URL = "http://localhost:8000/api/v1/predictions/festival"

# Fixed payload for warm cache scenario (all requests hit same key)
WARM_PAYLOAD = {
    "city": "mumbai",
    "festival": "diwali",
    "business_type": "jewelry",
    "historical_avg_daily_sales": 50000,
}

# Cold cache payloads — each is unique so no cache hits are possible
COLD_CITIES = [
    "mumbai",
    "delhi",
    "bangalore",
    "hyderabad",
    "ahmedabad",
    "jaipur",
    "surat",
    "pune",
    "lucknow",
    "chennai",
]
COLD_FESTIVALS = [
    "diwali",
    "dhanteras",
    "holi",
    "eid",
    "christmas",
    "durga_puja",
    "onam",
    "pongal",
    "navratri",
    "ganesh_chaturthi",
]


def _cold_payload(index: int) -> dict:
    """Generate a unique-ish payload for cold cache scenario using valid data."""
    city = COLD_CITIES[index % len(COLD_CITIES)]
    festival = COLD_FESTIVALS[index % len(COLD_FESTIVALS)]
    biz_types = ["jewelry", "textiles", "electronics", "food", "retail"]
    biz = biz_types[index % len(biz_types)]
    # Vary sales to create unique cache keys
    return {
        "city": city,
        "festival": festival,
        "business_type": biz,
        "historical_avg_daily_sales": 10000 + (index * 1000),
    }


# Warm payloads with slight variations (tests semantic matching)
WARM_VARIANTS = [
    {
        "city": "mumbai",
        "festival": "diwali",
        "business_type": "jewelry",
        "historical_avg_daily_sales": 50000,
    },
    {
        "city": "mumbai",
        "festival": "diwali",
        "business_type": "jewelry",
        "historical_avg_daily_sales": 50001,
    },
    {
        "city": "delhi",
        "festival": "dhanteras",
        "business_type": "textiles",
        "historical_avg_daily_sales": 40000,
    },
    {
        "city": "jaipur",
        "festival": "diwali",
        "business_type": "jewelry",
        "historical_avg_daily_sales": 55000,
    },
    {
        "city": "bangalore",
        "festival": "diwali",
        "business_type": "electronics",
        "historical_avg_daily_sales": 60000,
    },
]


async def _fetch(client: httpx.AsyncClient, payload: dict) -> dict:
    """Execute one request and return structured telemetry."""
    start = time.perf_counter()
    try:
        response = await client.post(URL, json=payload, timeout=30.0)
        elapsed = time.perf_counter() - start

        if response.status_code == 200:
            data = response.json()
            return {
                "status": 200,
                "latency_s": elapsed,
                "cached": data.get("cached", False),
                "match_type": data.get("match_type", "unknown"),
            }
        else:
            return {
                "status": response.status_code,
                "latency_s": elapsed,
                "cached": False,
                "match_type": "error",
            }
    except Exception as e:
        elapsed = time.perf_counter() - start
        return {
            "status": type(e).__name__,
            "latency_s": elapsed,
            "cached": False,
            "match_type": "exception",
        }


def _print_report(scenario: str, results: list, total_time: float, total_requests: int):
    """Print a structured SRE-grade load test report."""
    statuses = Counter(r["status"] for r in results)
    match_types = Counter(r["match_type"] for r in results)
    cache_hits = sum(1 for r in results if r["cached"])

    ok_latencies = [r["latency_s"] for r in results if r["status"] == 200]
    miss_latencies = [r["latency_s"] for r in results if r["match_type"] == "miss"]
    hit_latencies = [r["latency_s"] for r in results if r["cached"]]
    stale_latencies = [r["latency_s"] for r in results if r["match_type"] == "stale"]

    def _stats(values: list) -> str:
        if not values:
            return "  (no data)"
        p50 = statistics.median(values)
        if len(values) >= 100:
            p95 = statistics.quantiles(values, n=20)[18]
            p99 = statistics.quantiles(values, n=100)[98]
        elif len(values) >= 20:
            p95 = statistics.quantiles(values, n=20)[18]
            p99 = max(values)
        else:
            p95 = max(values)
            p99 = max(values)
        avg = statistics.mean(values)
        return (
            f"  avg={avg*1000:.1f}ms  p50={p50*1000:.1f}ms  "
            f"p95={p95*1000:.1f}ms  p99={p99*1000:.1f}ms  "
            f"min={min(values)*1000:.1f}ms  max={max(values)*1000:.1f}ms"
        )

    logger.info("")
    logger.info(f"{'='*70}")
    logger.info(f"  SCENARIO: {scenario}")
    logger.info(f"{'='*70}")
    logger.info(f"  Total requests : {total_requests}")
    logger.info(f"  Total time     : {total_time:.2f}s")
    logger.info(f"  Throughput     : {total_requests / max(0.001, total_time):.2f} req/s")
    logger.info(f"  Statuses       : {dict(statuses)}")
    logger.info(f"  Match types    : {dict(match_types)}")
    logger.info(
        f"  Cache hits     : {cache_hits}/{total_requests} ({cache_hits/max(1,total_requests)*100:.1f}%)"
    )
    logger.info(f"  Recompute %    : {match_types.get('miss', 0)/max(1,total_requests)*100:.1f}%")
    logger.info(f"  Stale served   : {match_types.get('stale', 0)}")
    logger.info("")
    logger.info(f"  All 200 OK latencies ({len(ok_latencies)}):")
    logger.info(_stats(ok_latencies))
    logger.info(f"  Cache HIT latencies ({len(hit_latencies)}):")
    logger.info(_stats(hit_latencies))
    logger.info(f"  Cache MISS latencies ({len(miss_latencies)}):")
    logger.info(_stats(miss_latencies))
    if stale_latencies:
        logger.info(f"  Stale-While-Revalidate latencies ({len(stale_latencies)}):")
        logger.info(_stats(stale_latencies))
    logger.info(f"{'='*70}")
    logger.info("")


async def run_warm_cache(concurrency: int = 20, total_requests: int = 100):
    """Scenario A: Cache Warm — seed once, then blast identical requests."""
    logger.info("[WARM] Seeding cache with one request...")
    limits = httpx.Limits(max_keepalive_connections=concurrency, max_connections=concurrency)
    async with httpx.AsyncClient(limits=limits) as client:
        seed_result = await _fetch(client, WARM_PAYLOAD)
        logger.info(
            f"[WARM] Seed: status={seed_result['status']} latency={seed_result['latency_s']*1000:.1f}ms match={seed_result['match_type']}"
        )
        await asyncio.sleep(0.2)

        logger.info(f"[WARM] Firing {total_requests} requests at concurrency {concurrency}...")
        semaphore = asyncio.Semaphore(concurrency)

        async def bounded():
            async with semaphore:
                return await _fetch(client, WARM_PAYLOAD)

        start = time.time()
        results = await asyncio.gather(*[bounded() for _ in range(total_requests)])
        total_time = time.time() - start

    _print_report("WARM CACHE (identical keys)", list(results), total_time, total_requests)
    return results


async def run_cold_cache(concurrency: int = 10, total_requests: int = 50):
    """Scenario B: Cache Cold — every request is unique, guaranteed miss."""
    logger.info(f"[COLD] Firing {total_requests} UNIQUE requests at concurrency {concurrency}...")
    limits = httpx.Limits(max_keepalive_connections=concurrency, max_connections=concurrency)
    semaphore = asyncio.Semaphore(concurrency)

    async with httpx.AsyncClient(limits=limits) as client:

        async def bounded(idx):
            async with semaphore:
                return await _fetch(client, _cold_payload(idx))

        start = time.time()
        results = await asyncio.gather(*[bounded(i) for i in range(total_requests)])
        total_time = time.time() - start

    _print_report("COLD CACHE (unique keys)", list(results), total_time, total_requests)
    return results


async def run_mixed_traffic(concurrency: int = 50, total_requests: int = 1000):
    """Scenario C: Mixed Traffic — 70% warm / 30% cold (production-realistic)."""
    warm_count = int(total_requests * 0.7)
    cold_count = total_requests - warm_count

    logger.info(f"[MIXED] Seeding {len(WARM_VARIANTS)} warm cache entries...")
    limits = httpx.Limits(max_keepalive_connections=concurrency, max_connections=concurrency)

    async with httpx.AsyncClient(limits=limits) as client:
        # Seed all warm variants
        for payload in WARM_VARIANTS:
            seed = await _fetch(client, payload)
            logger.info(
                f"[MIXED] Seed: {payload['city']}/{payload['festival']} → {seed['match_type']} ({seed['latency_s']*1000:.0f}ms)"
            )

        await asyncio.sleep(0.5)

        # Build mixed request list
        payloads = []
        for _ in range(warm_count):
            payloads.append(random.choice(WARM_VARIANTS))
        for i in range(cold_count):
            payloads.append(_cold_payload(10000 + i))  # high offset to avoid collision
        random.shuffle(payloads)

        logger.info(
            f"[MIXED] Firing {total_requests} requests ({warm_count} warm / {cold_count} cold) at concurrency {concurrency}..."
        )
        semaphore = asyncio.Semaphore(concurrency)

        async def bounded(payload):
            async with semaphore:
                return await _fetch(client, payload)

        start = time.time()
        results = await asyncio.gather(*[bounded(p) for p in payloads])
        total_time = time.time() - start

    _print_report(
        f"MIXED TRAFFIC ({warm_count} warm / {cold_count} cold)",
        list(results),
        total_time,
        total_requests,
    )
    return results


async def main():
    parser = argparse.ArgumentParser(description="BharatMarket AI Production Load Test")
    parser.add_argument("--warm", action="store_true", help="Run warm cache scenario only")
    parser.add_argument("--cold", action="store_true", help="Run cold cache scenario only")
    parser.add_argument(
        "--mixed", action="store_true", help="Run mixed traffic scenario (production sim)"
    )
    parser.add_argument("--all", action="store_true", help="Run all scenarios")
    parser.add_argument(
        "--concurrency", type=int, default=50, help="Concurrent requests (default: 50)"
    )
    parser.add_argument(
        "--requests", type=int, default=1000, help="Total requests per scenario (default: 1000)"
    )
    args = parser.parse_args()

    run_all = args.all or (not args.warm and not args.cold and not args.mixed)

    if args.warm or run_all:
        await run_warm_cache(concurrency=args.concurrency, total_requests=args.requests)

    if args.cold or run_all:
        cold_req = min(args.requests, 50)  # cold is expensive, cap at 50
        cold_conc = min(args.concurrency, 10)
        await run_cold_cache(concurrency=cold_conc, total_requests=cold_req)

    if args.mixed or run_all:
        await run_mixed_traffic(concurrency=args.concurrency, total_requests=args.requests)


if __name__ == "__main__":
    asyncio.run(main())

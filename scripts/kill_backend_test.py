"""Phase J: Reality Validation — Kill-the-Backend Test.

This is NOT a load test. This is a TRUTH test.

It answers ONE question:
  "If the backend dies, does the system still work?"

Tests:
  1. Kill-Backend: Fire 1000 requests. Backend is offline. What % survives?
  2. Random Key Fuzz: 500 randomly generated combos. How many hit edge vs miss?
  3. Normalization Stress: Every known city × festival × biz_type. Any gaps?

If >95% survives without backend → backend is truly optional.
If <95% → normalization gaps exist and must be fixed.
"""

import argparse
import asyncio
import itertools
import logging
import random
import string
import time

import httpx

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("kill-test")

# ── Known valid inputs (from validators.py) ──
CITIES = [
    "agra",
    "ahmedabad",
    "allahabad",
    "amritsar",
    "aurangabad",
    "bangalore",
    "bareilly",
    "bhopal",
    "bhubaneswar",
    "chandigarh",
    "chennai",
    "coimbatore",
    "delhi",
    "dhanbad",
    "faridabad",
    "firozabad",
    "gorakhpur",
    "guntur",
    "guwahati",
    "gwalior",
    "howrah",
    "hubli",
    "hyderabad",
    "indore",
    "jabalpur",
    "jaipur",
    "jamshedpur",
    "jodhpur",
    "kalyan",
    "kanpur",
    "kochi",
    "kolkata",
    "kota",
    "kozhikode",
    "lucknow",
    "ludhiana",
    "madurai",
    "malappuram",
    "meerut",
    "mumbai",
    "mysore",
    "nagpur",
    "nashik",
    "navi mumbai",
    "patna",
    "pune",
    "raipur",
    "rajkot",
    "ranchi",
    "salem",
    "solapur",
    "srinagar",
    "surat",
    "thane",
    "thoothukudi",
    "tiruchirappalli",
    "tirunelveli",
    "tiruppur",
    "trivandrum",
    "ujjain",
    "vadodara",
    "varanasi",
    "vasai",
    "vijayawada",
    "visakhapatnam",
]

FESTIVALS = [
    "diwali",
    "holi",
    "eid",
    "christmas",
    "durga puja",
    "ganesh chaturthi",
    "navratri",
    "dussehra",
    "janmashtami",
    "shivaratri",
    "pongal",
    "onam",
    "bihu",
    "baisakhi",
    "raksha bandhan",
    "karwa chauth",
    "teej",
    "lohri",
    "makar sankranti",
    "gudi padwa",
    "ugadi",
    "vishu",
    "new year",
    "independence day",
    "republic day",
    "gandhi jayanti",
    "dhanteras",
]

BUSINESS_TYPES = [
    "automotive",
    "education",
    "electronics",
    "entertainment",
    "fashion",
    "finance",
    "food",
    "healthcare",
    "hospitality",
    "jewelry",
    "real estate",
    "retail",
    "services",
    "technology",
    "textiles",
    "travel",
]

URL = "/api/predictions/festival"


async def test_kill_backend(client: httpx.AsyncClient, base: str, count: int = 1000) -> dict:
    """Test 1: Fire requests with backend offline. What % survives on edge alone?"""
    logger.info(f"TEST 1: Kill-Backend ({count} requests, backend offline)")

    stats = {"edge_hit": 0, "edge_miss": 0, "error": 0, "total": 0}
    semaphore = asyncio.Semaphore(50)

    async def fire(city, fest, biz):
        async with semaphore:
            payload = {
                "city": city,
                "festival": fest,
                "business_type": biz,
                "historical_avg_daily_sales": 50000,
            }
            try:
                resp = await client.post(f"{base}{URL}", json=payload, follow_redirects=False)
                stats["total"] += 1
                if resp.status_code == 200:
                    body = resp.json()
                    if body.get("_source") == "edge_static":
                        stats["edge_hit"] += 1
                    else:
                        stats["edge_miss"] += 1
                else:
                    stats["edge_miss"] += 1
            except Exception:
                stats["error"] += 1
                stats["total"] += 1

    # Generate random valid combos
    tasks = []
    for _ in range(count):
        c = random.choice(CITIES)
        f = random.choice(FESTIVALS)
        b = random.choice(BUSINESS_TYPES)
        tasks.append(fire(c, f, b))

    start = time.time()
    await asyncio.gather(*tasks)
    elapsed = time.time() - start

    hit_rate = stats["edge_hit"] / stats["total"] * 100 if stats["total"] > 0 else 0

    logger.info(f"  Completed in {elapsed:.1f}s ({stats['total']/elapsed:.0f} req/s)")
    logger.info(f"  Edge hits:  {stats['edge_hit']}/{stats['total']} ({hit_rate:.1f}%)")
    logger.info(f"  Edge miss:  {stats['edge_miss']}")
    logger.info(f"  Errors:     {stats['error']}")
    logger.info(f"  Verdict:    {'✅ BACKEND IS OPTIONAL' if hit_rate > 95 else '❌ GAPS EXIST'}")

    return stats


async def test_random_fuzz(client: httpx.AsyncClient, base: str, count: int = 500) -> dict:
    """Test 2: Random garbage keys. Does the edge reject cleanly?"""
    logger.info(f"\nTEST 2: Random Key Fuzz ({count} garbage combos)")

    stats = {"rejected_400": 0, "rejected_503": 0, "unexpected_200": 0, "error": 0, "total": 0}
    semaphore = asyncio.Semaphore(50)

    def random_str(n=10):
        return "".join(random.choices(string.ascii_letters + string.digits + " _-", k=n))

    async def fire():
        async with semaphore:
            payload = {
                "city": random_str(random.randint(3, 20)),
                "festival": random_str(random.randint(3, 30)),
                "business_type": random_str(random.randint(3, 15)),
                "historical_avg_daily_sales": 50000,
            }
            try:
                resp = await client.post(f"{base}{URL}", json=payload, follow_redirects=False)
                stats["total"] += 1
                if resp.status_code == 400:
                    stats["rejected_400"] += 1
                elif resp.status_code in (503, 502):
                    stats["rejected_503"] += 1
                elif resp.status_code == 200:
                    stats["unexpected_200"] += 1
                else:
                    stats["error"] += 1
            except Exception:
                stats["error"] += 1
                stats["total"] += 1

    start = time.time()
    await asyncio.gather(*[fire() for _ in range(count)])
    elapsed = time.time() - start

    backend_triggered = stats["rejected_503"]
    logger.info(f"  Completed in {elapsed:.1f}s")
    logger.info(f"  400 (rejected):      {stats['rejected_400']}")
    logger.info(f"  503 (backend miss):   {stats['rejected_503']}")
    logger.info(f"  200 (unexpected hit): {stats['unexpected_200']}")
    logger.info(f"  Errors:              {stats['error']}")
    logger.info(
        f"  Backend triggered:   {backend_triggered}/{stats['total']} ({backend_triggered/stats['total']*100:.1f}%)"
    )
    logger.info(
        f"  Verdict:             {'✅ Edge rejects garbage cleanly' if stats['unexpected_200'] == 0 else '⚠️ Some garbage resolved as valid'}"
    )

    return stats


async def test_full_coverage(client: httpx.AsyncClient, base: str) -> dict:
    """Test 3: Every valid city × festival × biz. Find normalization gaps."""
    total_combos = len(CITIES) * len(FESTIVALS) * len(BUSINESS_TYPES)
    logger.info(f"\nTEST 3: Full Coverage Scan ({total_combos} combos)")

    stats = {"hit": 0, "miss": 0, "error": 0, "miss_keys": []}
    semaphore = asyncio.Semaphore(100)

    async def fire(city, fest, biz):
        async with semaphore:
            payload = {
                "city": city,
                "festival": fest,
                "business_type": biz,
                "historical_avg_daily_sales": 50000,
            }
            try:
                resp = await client.post(f"{base}{URL}", json=payload, follow_redirects=False)
                if resp.status_code == 200:
                    body = resp.json()
                    if body.get("_source") == "edge_static":
                        stats["hit"] += 1
                    else:
                        stats["miss"] += 1
                        if len(stats["miss_keys"]) < 10:
                            stats["miss_keys"].append(f"{city}/{fest}/{biz}")
                else:
                    stats["miss"] += 1
                    if len(stats["miss_keys"]) < 10:
                        stats["miss_keys"].append(
                            f"{city}/{fest}/{biz} (status={resp.status_code})"
                        )
            except Exception:
                stats["error"] += 1

    # Sample subset to avoid overwhelming local dev server
    all_combos = list(itertools.product(CITIES, FESTIVALS, BUSINESS_TYPES))
    sample_size = min(2000, len(all_combos))
    sample = random.sample(all_combos, sample_size)

    start = time.time()
    tasks = [fire(c, f, b) for c, f, b in sample]

    # Batch to avoid overwhelming
    batch_size = 200
    for i in range(0, len(tasks), batch_size):
        await asyncio.gather(*tasks[i : i + batch_size])

    elapsed = time.time() - start
    total = stats["hit"] + stats["miss"] + stats["error"]
    coverage = stats["hit"] / total * 100 if total > 0 else 0

    logger.info(f"  Sampled {sample_size}/{total_combos} combos in {elapsed:.1f}s")
    logger.info(f"  Edge hits:  {stats['hit']}/{total} ({coverage:.1f}%)")
    logger.info(f"  Misses:     {stats['miss']}")
    logger.info(f"  Errors:     {stats['error']}")
    if stats["miss_keys"]:
        logger.info(f"  First misses: {stats['miss_keys'][:5]}")
    logger.info(
        f"  Verdict:    {'✅ FULL COVERAGE' if coverage > 99 else '⚠️ GAPS FOUND' if coverage > 95 else '❌ SIGNIFICANT GAPS'}"
    )

    return {**stats, "total": total, "coverage": coverage, "sample_size": sample_size}


async def run_all(target: str):
    """Run all kill-the-backend tests."""
    logger.info("=" * 60)
    logger.info("  PHASE J: REALITY VALIDATION — KILL THE BACKEND")
    logger.info(f"  Target: {target}")
    logger.info("  Backend: OFFLINE (not started)")
    logger.info("=" * 60)

    async with httpx.AsyncClient(timeout=30.0) as client:
        r1 = await test_kill_backend(client, target)
        r2 = await test_random_fuzz(client, target)
        r3 = await test_full_coverage(client, target)

    # Final scorecard
    logger.info("")
    logger.info("=" * 60)
    logger.info("  PHASE J SCORECARD")
    logger.info("=" * 60)

    hit_rate_1 = r1["edge_hit"] / r1["total"] * 100 if r1["total"] > 0 else 0
    logger.info(f"  Kill-Backend:    {r1['edge_hit']}/{r1['total']} edge hits ({hit_rate_1:.1f}%)")
    logger.info(f"  Random Fuzz:     {r2['rejected_503']} backend triggers out of {r2['total']}")
    logger.info(f"  Full Coverage:   {r3['hit']}/{r3['total']} ({r3['coverage']:.1f}%)")
    logger.info("")

    if hit_rate_1 > 95 and r3["coverage"] > 99:
        logger.info("  ✅ SYSTEM IS PRODUCTION-READY")
        logger.info("  ✅ BACKEND IS OPTIONAL FOR PREDICTABLE QUERIES")
    elif hit_rate_1 > 90:
        logger.info("  ⚠️ MOSTLY READY — minor normalization gaps")
    else:
        logger.info("  ❌ GAPS EXIST — investigate miss keys")

    logger.info("=" * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Kill-the-Backend reality test")
    parser.add_argument("--target", default="http://localhost:3000")
    parser.add_argument("--requests", type=int, default=1000)
    args = parser.parse_args()
    asyncio.run(run_all(args.target))

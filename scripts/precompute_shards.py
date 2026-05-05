"""Phase G+H: Precompute & Export Sharded Static Dataset (Versioned).

Generates prediction results for ALL valid city × festival × business_type
combinations and exports them as city-sharded JSON files for Vercel edge serving.

Output: frontend/next-app/public/data/predictions/{city}.json
Each shard: ~400-800 entries, ~38KB each (well within limits).

Automation:
  - Run manually:  py -3.12 scripts/precompute_shards.py
  - With version:   py -3.12 scripts/precompute_shards.py --version v2
  - CI/CD cron:     Schedule weekly via GitHub Actions or Vercel cron
"""

import argparse
import asyncio
import json
import logging
import os
import sys
import time
from pathlib import Path

# Ensure backend is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "apps"))

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("MOCK_AUTH", "true")
os.environ.setdefault("DATABASE_URL", "sqlite:///./test.db")

from backend.domain.validators import (
    _DEFAULT_BUSINESS_TYPES,
    _DEFAULT_CITIES,
    _DEFAULT_FESTIVALS,
    normalize_festival_key,
    normalize_key,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("precompute_shards")

# Default historical_avg_daily_sales for precomputation
# We use a standard baseline; edge route can scale results proportionally
DEFAULT_SALES = 50000.0

# Output directory
OUTPUT_DIR = (
    Path(__file__).resolve().parent.parent
    / "frontend"
    / "next-app"
    / "public"
    / "data"
    / "predictions"
)


async def compute_one(city: str, festival: str, business_type: str) -> dict | None:
    """Compute a single prediction, returning the result dict or None on failure."""
    from backend.domain.prediction.orchestrator import orchestrate_festival_prediction

    try:
        result = await orchestrate_festival_prediction(
            city=city,
            festival=festival,
            business_type=business_type,
            historical_avg_daily_sales=DEFAULT_SALES,
            historical_series=None,
        )
        return result
    except Exception as e:
        logger.debug(f"Skip {city}/{festival}/{business_type}: {e}")
        return None


async def precompute_city_shard(city: str, festivals: list, biz_types: list) -> dict:
    """Precompute all festival × business_type combos for a single city."""
    shard = {}
    semaphore = asyncio.Semaphore(10)  # Control concurrency per city

    async def worker(fest, biz):
        async with semaphore:
            result = await compute_one(city, fest, biz)
            if result:
                key = f"{normalize_festival_key(fest)}:{normalize_key(biz)}"
                shard[key] = {
                    "prediction": result.get("prediction", {}),
                    "factors": result.get("factors", {}),
                    "confidence": result.get("confidence", 0),
                    "model_used": result.get("model_used", "unknown"),
                }

    tasks = [worker(f, b) for f in festivals for b in biz_types]
    await asyncio.gather(*tasks, return_exceptions=True)
    return shard


async def main():
    """Main precomputation loop — generates one JSON shard per city."""
    cities = sorted(_DEFAULT_CITIES)
    festivals = sorted(_DEFAULT_FESTIVALS)
    biz_types = sorted(_DEFAULT_BUSINESS_TYPES)

    total_combos = len(cities) * len(festivals) * len(biz_types)
    logger.info(
        f"Precomputing {total_combos} combinations "
        f"({len(cities)} cities × {len(festivals)} festivals × {len(biz_types)} biz types)"
    )

    # Initialize the app lifespan for DB/cache access
    from backend.api.main import app, lifespan

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    async with lifespan(app):
        start = time.time()
        total_entries = 0
        total_bytes = 0

        for i, city in enumerate(cities):
            city_start = time.time()
            shard = await precompute_city_shard(city, festivals, biz_types)

            # Write shard
            shard_path = OUTPUT_DIR / f"{normalize_key(city).replace(' ', '_')}.json"
            shard_json = json.dumps(shard, separators=(",", ":"))  # Compact JSON
            shard_path.write_text(shard_json, encoding="utf-8")

            shard_size = len(shard_json.encode("utf-8"))
            total_entries += len(shard)
            total_bytes += shard_size

            city_elapsed = time.time() - city_start
            logger.info(
                f"[{i+1}/{len(cities)}] {city}: "
                f"{len(shard)} entries, {shard_size/1024:.1f}KB, {city_elapsed:.1f}s"
            )

        elapsed = time.time() - start

        # Write manifest (list of available shards + version)
        version = os.environ.get("DATASET_VERSION", "v1")
        manifest = {
            "version": version,
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "cities": [normalize_key(c).replace(" ", "_") for c in cities],
            "total_entries": total_entries,
            "total_bytes": total_bytes,
            "baseline_daily_sales": DEFAULT_SALES,
        }
        manifest_path = OUTPUT_DIR / "_manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

        logger.info("=" * 60)
        logger.info("PRECOMPUTATION COMPLETE")
        logger.info(f"  Cities: {len(cities)}")
        logger.info(f"  Total entries: {total_entries}")
        logger.info(f"  Total size: {total_bytes/1024/1024:.2f} MB")
        logger.info(f"  Avg shard: {total_bytes/len(cities)/1024:.1f} KB")
        logger.info(f"  Time: {elapsed:.1f}s")
        logger.info(f"  Output: {OUTPUT_DIR}")
        logger.info("=" * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Precompute prediction shards")
    parser.add_argument("--version", default="v1", help="Dataset version tag (e.g. v1, v2)")
    args = parser.parse_args()
    os.environ["DATASET_VERSION"] = args.version
    asyncio.run(main())

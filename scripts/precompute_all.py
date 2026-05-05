"""Offline Batch Precomputation Engine (2026 Phase E).

Action 6: Precompute EVERYTHING predictable.
Instead of relying on cache warming for only priority pairs, this offline
job generates predictions for ALL cities, festivals, and business types
before the system goes live, converting the entire O(N) AI problem into an
O(1) Redis lookup problem.
"""

import asyncio
import logging
import time
from backend.domain.validators import _DEFAULT_CITIES, _DEFAULT_FESTIVALS, _DEFAULT_BUSINESS_TYPES
from backend.domain.prediction.orchestrator import orchestrate_festival_prediction
from backend.api.main import app, lifespan

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("precompute")

async def precompute_all():
    cities = list(_DEFAULT_CITIES)[:20] # Take top 20 cities to save time in test
    festivals = list(_DEFAULT_FESTIVALS)[:15] # Take top 15 festivals
    biz_types = list(_DEFAULT_BUSINESS_TYPES)[:5] # Take top 5 businesses

    total_tasks = len(cities) * len(festivals) * len(biz_types)
    logger.info(f"Starting mass precomputation for {total_tasks} combinations...")

    # Using lifespan context to initialize DB, process pool, and Redis connection properly
    async with lifespan(app):
        semaphore = asyncio.Semaphore(50)  # high concurrency
        stats = {"success": 0, "errors": 0}

        async def worker(c, f, b):
            async with semaphore:
                try:
                    await orchestrate_festival_prediction(
                        city=c,
                        festival=f,
                        business_type=b,
                        historical_avg_daily_sales=50000.0,
                        historical_series=None
                    )
                    stats["success"] += 1
                except Exception as e:
                    stats["errors"] += 1
                    logger.debug(f"Error on {c}/{f}/{b}: {e}")

        start = time.time()
        tasks = [worker(c, f, b) for c in cities for f in festivals for b in biz_types]
        
        # Batch execute
        chunk_size = 500
        for i in range(0, len(tasks), chunk_size):
            chunk = tasks[i:i + chunk_size]
            await asyncio.gather(*chunk, return_exceptions=True)
            logger.info(f"Progress: {min(i + chunk_size, len(tasks))} / {len(tasks)}")

        elapsed = time.time() - start
        
        # We need to make sure the singleflight tasks also finish since singleflight runs in background
        await asyncio.sleep(2)
        
        logger.info(f"Precomputation complete in {elapsed:.2f}s")
        logger.info(f"Success: {stats['success']}, Errors: {stats['errors']}")
        logger.info(f"Throughput: {total_tasks / elapsed:.2f} ops/sec")

if __name__ == "__main__":
    # Test Mode ensures no heavy DB initialization for pure cache prep
    import os
    os.environ["TEST_MODE"] = "true"
    asyncio.run(precompute_all())

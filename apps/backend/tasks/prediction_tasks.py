"""Async Celery tasks for festival predictions.

Offloads heavy AI and TimeGPT forecasting to background workers to prevent 
event loop blocking and ensure low API latency.
"""

import logging
import asyncio
import time
from typing import Dict, Any, List, Optional
from celery import shared_task

from backend.domain.prediction.orchestrator import orchestrate_festival_prediction
from backend.core.cache.prediction import get_prediction_cache

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    max_retries=3,
    queue="predictions",
    soft_time_limit=120,
    time_limit=300,
)
def generate_prediction_async(
    self,
    city: str,
    festival: str,
    business_type: str,
    historical_avg_daily_sales: float,
    historical_series: Optional[List[Dict]] = None,
    request_id: str = None,
) -> Dict[str, Any]:
    """
    Async prediction generation task with caching and observability.
    """
    start_time = time.time()
    logger.info(f"[Task {self.request.id}] Starting prediction for {city}/{festival}")

    async def _run_async():
        return await orchestrate_festival_prediction(
            city=city,
            festival=festival,
            business_type=business_type,
            historical_avg_daily_sales=historical_avg_daily_sales,
            historical_series=historical_series,
        )

    try:
        # Run the async orchestrator in the worker thread
        result = asyncio.run(_run_async())

        duration = time.time() - start_time
        logger.info(f"[Task {self.request.id}] Prediction completed in {duration:.2f}s")

        return {
            "task_id": str(self.request.id),
            "status": "completed",
            "result": result,
            "request_id": request_id,
        }

    except Exception as exc:
        logger.error(f"[Task {self.request.id}] Prediction failed: {exc}")
        raise

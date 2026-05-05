"""Startup Route Warmer – NOT a self-pinger.

Architecture note (why we removed the internal self-ping loop)
--------------------------------------------------------------
The previous version contained an asyncio task that hit /health every 8 minutes
from *inside* the same process it was trying to keep alive.  This is a hack that:
  - generates fake traffic in your own access logs
  - does not actually prevent Render from sleeping (the platform measures
    *inbound* HTTP connections from its load balancer, not loopback requests)
  - wastes one asyncio task slot for the lifetime of the process

The real cold-start prevention is done EXTERNALLY:
  → cron-job.org pings your PUBLIC URL every 11 minutes (free, external, real traffic)
  → Setup instructions: deploy/cron_job_setup.md

What this file DOES provide (and which is genuinely useful)
-----------------------------------------------------------
Startup warmup: immediately after the lifespan boot completes, fire lightweight
GETs at the 3 routes with the heaviest import chains.  This ensures the first
*real* user request doesn't pay the Python module-import tax (~200-400ms for
google-generativeai, langchain, chromadb) on top of network latency.

This is NOT fake traffic.  It runs ONCE at process startup, produces a handful
of log lines, and then exits.  The process has to boot those modules eventually;
we just move the cost to before user traffic arrives.
"""

from __future__ import annotations

import asyncio
import logging
import os
import time
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Startup warmup configuration
# ---------------------------------------------------------------------------

_WARMUP_DELAY_S = float(os.environ.get("WARMUP_DELAY_S", "5"))  # let DB pools init first
_WARMUP_TIMEOUT_S = float(os.environ.get("WARMUP_TIMEOUT_S", "20"))

# GET-only, idempotent routes whose module chains we want pre-loaded.
# Each one forces a different set of heavy imports into the interpreter cache.
_WARMUP_ROUTES = [
    "/health",                              # FastAPI core + DB ping
    "/api/v1/predictions/festivals/mumbai", # google-generativeai + IndianMarketCalendar
    "/api/v1/search/health",               # chromadb + search_service
]

# ---------------------------------------------------------------------------
# Warmup implementation
# ---------------------------------------------------------------------------

class StartupWarmer:
    """Fires one-shot GETs at critical routes immediately after boot.

    This object is intentionally NOT a long-running background task.
    run() returns after warmup completes (or times out).
    """

    def __init__(self, base_url: Optional[str] = None) -> None:
        self.base_url = (
            base_url
            or os.environ.get("PUBLIC_URL", "http://localhost:8000")
        ).rstrip("/")
        self._result: dict = {}

    async def run(self) -> dict:
        """Execute warmup. Awaitable, completes in < WARMUP_TIMEOUT_S seconds."""
        await asyncio.sleep(_WARMUP_DELAY_S)  # give DB pool time to connect

        logger.info(f"[StartupWarmer] Warming {len(_WARMUP_ROUTES)} routes…")
        t0 = time.perf_counter()

        async with httpx.AsyncClient(
            timeout=httpx.Timeout(_WARMUP_TIMEOUT_S),
            follow_redirects=True,
        ) as client:
            tasks = [self._touch(client, route) for route in _WARMUP_ROUTES]
            results = await asyncio.gather(*tasks, return_exceptions=True)

        elapsed = round((time.perf_counter() - t0) * 1000)
        ok = sum(1 for r in results if r is True)

        self._result = {
            "routes_attempted": len(_WARMUP_ROUTES),
            "routes_ok": ok,
            "elapsed_ms": elapsed,
        }
        logger.info(
            f"[StartupWarmer] Done – {ok}/{len(_WARMUP_ROUTES)} OK in {elapsed}ms"
        )
        return self._result

    async def _touch(self, client: httpx.AsyncClient, route: str) -> bool:
        url = f"{self.base_url}{route}"
        try:
            resp = await client.get(url)
            ok = resp.status_code < 500
            logger.debug(f"[StartupWarmer] {route} → {resp.status_code}")
            return ok
        except Exception as exc:
            logger.debug(f"[StartupWarmer] {route} failed: {exc}")
            return False


# ---------------------------------------------------------------------------
# FastAPI lifespan helpers
# ---------------------------------------------------------------------------

async def install_keepalive(app, settings) -> None:
    """Run the one-shot startup warmup.

    Named 'install_keepalive' for backward compatibility with main.py wiring.
    The actual periodic keepalive is handled externally by cron-job.org.
    See: deploy/cron_job_setup.md
    """
    base_url = (
        getattr(settings, "public_url", None)
        or os.environ.get("PUBLIC_URL", "http://localhost:8000")
    )
    warmer = StartupWarmer(base_url=base_url)
    app.state.startup_warmer = warmer

    # Fire-and-forget so it doesn't block the lifespan yield
    asyncio.create_task(warmer.run(), name="startup-warmup")
    logger.info(f"[StartupWarmer] Scheduled (base_url={base_url})")


async def shutdown_keepalive(app) -> None:
    """No-op: startup warmer has no long-running task to cancel."""
    logger.debug("[StartupWarmer] Shutdown – nothing to cancel")

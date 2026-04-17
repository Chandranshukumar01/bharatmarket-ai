"""FastAPI lifespan events for Phase 3 structured concurrency.

Root owner of all async resources:
- HTTP client (lifespan-managed, not global)
- Supervisor (application-scoped background tasks)
- Guaranteed cleanup on shutdown
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
import httpx
import logging

from backend.utils.supervisor import Supervisor

logger = logging.getLogger(__name__)


@asynccontextmanager
async def app_lifespan(app: FastAPI):
    """Phase 3 Lifespan - root resource owner.
    
    All resources are:
    - Created on startup
    - Stored in app.state
    - Guaranteed cleanup on shutdown
    """
    logger.info("Application starting up...")
    
    # STARTUP: Create lifespan-managed resources
    limits = httpx.Limits(max_connections=100, max_keepalive_connections=20)
    app.state.http_client = httpx.AsyncClient(
        limits=limits,
        timeout=httpx.Timeout(10.0, connect=5.0),
    )
    logger.info("HTTP client initialized")
    
    app.state.supervisor = Supervisor()
    logger.info("Supervisor initialized")
    
    yield  # Application runs here
    
    # SHUTDOWN: Guaranteed cleanup (reverse order)
    logger.info("Application shutting down...")
    
    # Shutdown Supervisor (cancels all background tasks)
    await app.state.supervisor.shutdown(timeout=5.0)
    logger.info("Supervisor shutdown complete")
    
    # Close HTTP client
    await app.state.http_client.aclose()
    logger.info("HTTP client closed")

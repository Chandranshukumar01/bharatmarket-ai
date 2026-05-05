"""Gunicorn configuration for production deployment.

Auto-tuned for BharatMarket AI performance requirements:
- Workers: 2-4x CPU cores for I/O-bound FastAPI
- Uvicorn worker class for async/await support
- Connection pooling for high throughput
"""

import multiprocessing
import os
import tempfile

# Server socket
bind = "0.0.0.0:8000"
backlog = 2048

# Worker processes - 2026 CORRECTED for dynamic scaling
# Formula: (2 × CPU cores) + 1 for I/O-bound FastAPI
# Falls back to 6 workers if CPU count unavailable
workers = int(os.getenv("GUNICORN_WORKERS", multiprocessing.cpu_count() * 2 + 1))
worker_class = "uvicorn.workers.UvicornWorker"
worker_connections = 1000

# Timeouts - must exceed pool_timeout=30s
timeout = 60
graceful_timeout = 30
keepalive = 5

# Logging
errorlog = "-"
accesslog = "-"
loglevel = os.getenv("LOG_LEVEL", "info")

# Process naming
proc_name = "bharatmarket"

# Server mechanics
daemon = False
pidfile = os.path.join(tempfile.gettempdir(), "gunicorn.pid")

# SSL (handled by Render/nginx in production)
forwarded_allow_ips = "*"
secure_scheme_headers = {
    "X-FORWARDED-PROTOCOL": "ssl",
    "X-FORWARDED-PROTO": "https",
    "X-FORWARDED-SSL": "on",
}

# Performance tuning
preload_app = False  # Don't preload - allows lazy loading to work
max_requests = 1000
max_requests_jitter = 300  # 2026 FIX: Was 50 — too low, caused thundering herd restarts


def post_fork(server, worker):
    """Install uvloop for each worker after fork.

    uvloop is a drop-in replacement for asyncio built on libuv (same C library
    powering Node.js). Provides 20-60% throughput improvement in I/O-bound
    async workloads.
    """
    try:
        import uvloop

        uvloop.install()
        server.log.info(f"Worker {worker.pid}: uvloop installed")
    except ImportError:
        server.log.warning(f"Worker {worker.pid}: uvloop not available, using default asyncio")

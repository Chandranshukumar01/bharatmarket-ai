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

# Worker processes - 2026 CORRECTED for 1000 RPS target
# Formula: Conservative 6-8 workers (not auto-scaled)
# Reason: Diminishing returns after 8 workers, context switching overhead
# Pool: 8 workers × 15 connections = 120 total (safe for PostgreSQL max=150)
workers = 6  # Start with 6, can scale to 8 if CPU allows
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
max_requests_jitter = 50

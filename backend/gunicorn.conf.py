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

# Worker processes - auto-detect CPU cores
# Formula: (2 x $num_cores) + 1 = 4-9 workers on typical 4-core systems
workers = multiprocessing.cpu_count() * 2 + 1
worker_class = "uvicorn.workers.UvicornWorker"
worker_connections = 1000
timeout = 120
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

"""
Gunicorn Production Configuration for BharatMarket AI
Target: 10k RPS, p95 < 50ms
Phase 2B: Added graceful shutdown and lifecycle management for chaos resilience

Usage:
    gunicorn apps.backend.api.factory:app -c gunicorn.conf.py
"""

import multiprocessing
import os
import signal
import sys
import time
from typing import Any

# Server socket
bind = "0.0.0.0:8000"
backlog = 2048

# Worker processes - Phase 2C FIX: reduced to 4 to minimize event loop contention.
# Previous 8 workers caused excessive context switching and event loop blocking
# under chaos load. 4 workers per container = 8 total, sufficient for failover.
workers = 4
worker_class = "uvicorn.workers.UvicornWorker"
worker_connections = 1000
timeout = 120
keepalive = 65

# Worker lifecycle - prevents memory leaks
max_requests = 1000
max_requests_jitter = 100
preload_app = True

# Phase 2B: Graceful shutdown configuration
# Give in-flight requests time to complete during pod termination
graceful_timeout = 30  # Seconds to wait for requests to complete
worker_abort_timeout = 60  # Hard kill after this time

# Phase 2B: Connection draining
# Workers stop accepting new connections after SIGTERM, finish in-flight requests
capture_output = True
enable_stdio_inheritance = False

# Logging
accesslog = "-"  # stdout
errorlog = "-"   # stderr
loglevel = "info"

# Process naming
proc_name = "bharatmarket-api"

# Server mechanics
daemon = False
# pidfile removed for Docker compatibility

# SSL (handled by nginx in production)
# keyfile = "/path/to/key"
# certfile = "/path/to/cert"

# Server hooks
def on_starting(server):
    """Called just before the master process is initialized."""
    print(f"[GUNICORN] Starting with {workers} workers")
    print(f"[GUNICORN] Binding to {bind}")
    print(f"[GUNICORN] Worker class: {worker_class}")


def on_reload(server):
    """Called when receiving SIGHUP signal."""
    print("[GUNICORN] Reloading configuration...")


def when_ready(server):
    """Called just after the server is started."""
    print("[GUNICORN] Server ready - accepting connections")
    print(f"[GUNICORN] Process PID: {os.getpid()}")


# Phase 2B: Graceful shutdown hooks for K8s lifecycle

def pre_fork(server, worker):
    """Called just before a worker is forked."""
    pass


def post_fork(server, worker):
    """Called just after a worker has been forked."""
    print(f"[GUNICORN] Worker {worker.pid} forked and ready")
    worker.log.info(f"Worker {worker.pid} forked and ready")


def worker_int(worker):
    """Called when a worker receives SIGINT or SIGQUIT."""
    print(f"[GUNICORN] Worker {worker.pid} interrupted - starting graceful shutdown")
    worker.log.info(f"Worker {worker.pid} interrupted - graceful shutdown initiated")
    
    # Phase 2B: Set worker as not ready to stop receiving new traffic
    try:
        # Signal to health checks that this worker is shutting down
        import os
        # Create a marker file that health checks can look for
        marker_path = f"/tmp/gunicorn_worker_{worker.pid}_shutting_down"
        with open(marker_path, 'w') as f:
            f.write(str(time.time()))
    except Exception as e:
        print(f"[GUNICORN] Warning: Could not create shutdown marker: {e}")


def worker_abort(worker):
    """Called when a worker receives SIGABRT (hard kill)."""
    print(f"[GUNICORN] Worker {worker.pid} aborted (hard kill)")
    worker.log.error(f"Worker {worker.pid} aborted - hard kill received")


def on_exit(server):
    """Called just before exiting Gunicorn."""
    print("[GUNICORN] Master process shutting down - cleaning up")
    
    # Phase 2B: Cleanup shutdown markers
    try:
        import glob
        for marker in glob.glob("/tmp/gunicorn_worker_*_shutting_down"):
            os.remove(marker)
    except Exception as e:
        print(f"[GUNICORN] Warning: Error cleaning up shutdown markers: {e}")


# Signal handling for K8s Pod lifecycle
# K8s sends SIGTERM first, then SIGKILL after terminationGracePeriodSeconds

def sigterm_handler(signum, frame):
    """Handle SIGTERM from K8s - initiate graceful shutdown."""
    print("[GUNICORN] SIGTERM received - initiating graceful shutdown")
    print(f"[GUNICORN] Will wait up to {graceful_timeout}s for in-flight requests")
    
    # Set global shutdown flag that workers can check
    os.environ['GUNICORN_SHUTTING_DOWN'] = '1'
    
    # Don't exit here - let Gunicorn's normal SIGTERM handling proceed
    # This just adds our logging and flag setting


# Register signal handler (only in master process)
if os.environ.get('GUNICORN_MASTER_PID') == str(os.getpid()):
    signal.signal(signal.SIGTERM, sigterm_handler)

"""Custom Prometheus metrics for BharatMarket AI.

This module exposes application-specific metrics that complement
the default prometheus-fastapi-instrumentator metrics.
"""

import time
from typing import Optional

try:
    from prometheus_client import Gauge, Histogram, Counter, Info, generate_latest, CONTENT_TYPE_LATEST
    from prometheus_client.core import CollectorRegistry
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False
    # No-op classes for when prometheus_client is not available
    class _NoOpMetric:
        def observe(self, *args, **kwargs): pass
        def set(self, *args, **kwargs): pass
        def inc(self, *args, **kwargs): pass
        def labels(self, *args, **kwargs): return self
    Gauge = Histogram = Counter = Info = _NoOpMetric
    CollectorRegistry = None
    def generate_latest(*args): return b""
    CONTENT_TYPE_LATEST = "text/plain"

import structlog

logger = structlog.get_logger(__name__)

# Registry for custom metrics
_custom_registry = CollectorRegistry() if PROMETHEUS_AVAILABLE else None

# ============================================================================
# Application Metrics Definitions
# ============================================================================

# Event loop lag - critical for detecting async blocking
# Labels: pod (automatic from K8s downward API)
event_loop_lag_seconds = Gauge(
    "event_loop_lag_seconds",
    "Event loop blocking time in seconds (time between scheduled and actual wake)",
    ["pod"],
    registry=_custom_registry
)

# Redis operation latency histogram
# Labels: operation (get, set, delete, etc.), result (hit, miss, error)
redis_latency_ms = Histogram(
    "redis_latency_ms",
    "Redis operation latency in milliseconds",
    ["operation", "result", "pod"],
    buckets=[0.5, 1, 2, 5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000],
    registry=_custom_registry
)

# Connection pool utilization gauge
# Labels: pool_type (httpx, postgres, redis), endpoint (for httpx)
connection_pool_usage = Gauge(
    "connection_pool_usage",
    "Current connection pool utilization (0.0-1.0 ratio)",
    ["pool_type", "endpoint", "pod"],
    registry=_custom_registry
)

connection_pool_active = Gauge(
    "connection_pool_active",
    "Number of active connections in pool",
    ["pool_type", "endpoint", "pod"],
    registry=_custom_registry
)

connection_pool_max = Gauge(
    "connection_pool_max",
    "Maximum allowed connections in pool",
    ["pool_type", "endpoint", "pod"],
    registry=_custom_registry
)

# Queue wait time histogram - critical for tail latency analysis
# Labels: queue_type (db_pool, httpx_pool, task_queue)
queue_wait_time = Histogram(
    "queue_wait_time_ms",
    "Time spent waiting in queue before processing",
    ["queue_type", "pod"],
    buckets=[0.5, 1, 2, 5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000],
    registry=_custom_registry
)

# Application info metric
app_info = Info(
    "bharatmarket_app",
    "Application metadata",
    registry=_custom_registry
)

# Request counter by endpoint (complements instrumentator)
request_counter = Counter(
    "bharatmarket_requests_total",
    "Total requests by endpoint and status",
    ["endpoint", "method", "status", "pod"],
    registry=_custom_registry
)

# Database query latency
db_query_latency_ms = Histogram(
    "db_query_latency_ms",
    "Database query latency in milliseconds",
    ["operation", "table", "pod"],
    buckets=[0.5, 1, 2, 5, 10, 25, 50, 100, 250, 500, 1000, 2500],
    registry=_custom_registry
)

# Cache operation counter (detailed breakdown)
cache_operations = Counter(
    "cache_operations_total",
    "Total cache operations with hit/miss breakdown",
    ["operation", "result", "layer", "pod"],
    registry=_custom_registry
)


# ============================================================================
# Metrics Helper Functions
# ============================================================================

_pod_name: str = "unknown"

def set_pod_name(name: str):
    """Set the pod name from K8s downward API for all metric labels."""
    global _pod_name
    _pod_name = name
    logger.info(f"Pod name set for metrics: {name}")


def get_pod_name() -> str:
    """Get the current pod name for metric labels."""
    return _pod_name


def init_app_info(version: str, environment: str):
    """Initialize application info metric."""
    if PROMETHEUS_AVAILABLE:
        app_info.info({
            "version": version,
            "environment": environment,
        })


def record_event_loop_lag(lag_seconds: float):
    """Record event loop lag metric.
    
    Args:
        lag_seconds: Time between when event loop was scheduled to wake
                     and when it actually woke (excludes intended sleep time)
    """
    if lag_seconds > 0:
        event_loop_lag_seconds.labels(pod=_pod_name).set(lag_seconds)


def record_redis_latency(operation: str, result: str, duration_ms: float):
    """Record Redis operation latency.
    
    Args:
        operation: Type of Redis operation (get, set, delete, etc.)
        result: Operation result (hit, miss, error)
        duration_ms: Latency in milliseconds
    """
    redis_latency_ms.labels(
        operation=operation,
        result=result,
        pod=_pod_name
    ).observe(duration_ms)


def record_connection_pool_stats(
    pool_type: str,
    active: int,
    max_size: int,
    endpoint: str = "default"
):
    """Record connection pool utilization stats.
    
    Args:
        pool_type: Type of pool (httpx, postgres, redis)
        active: Number of active connections
        max_size: Maximum pool size
        endpoint: Optional endpoint identifier (for httpx pools)
    """
    utilization = active / max_size if max_size > 0 else 0
    
    connection_pool_usage.labels(
        pool_type=pool_type,
        endpoint=endpoint,
        pod=_pod_name
    ).set(utilization)
    
    connection_pool_active.labels(
        pool_type=pool_type,
        endpoint=endpoint,
        pod=_pod_name
    ).set(active)
    
    connection_pool_max.labels(
        pool_type=pool_type,
        endpoint=endpoint,
        pod=_pod_name
    ).set(max_size)


def record_queue_wait(queue_type: str, wait_ms: float):
    """Record queue wait time.
    
    Args:
        queue_type: Type of queue (db_pool, httpx_pool, task_queue)
        wait_ms: Time spent waiting in milliseconds
    """
    queue_wait_time.labels(
        queue_type=queue_type,
        pod=_pod_name
    ).observe(wait_ms)


def record_request(endpoint: str, method: str, status_code: int):
    """Record request counter.
    
    Args:
        endpoint: Request endpoint path
        method: HTTP method
        status_code: Response status code
    """
    request_counter.labels(
        endpoint=endpoint,
        method=method,
        status=status_code,
        pod=_pod_name
    ).inc()


def record_db_query(operation: str, table: str, duration_ms: float):
    """Record database query latency.
    
    Args:
        operation: SQL operation (SELECT, INSERT, UPDATE, DELETE)
        table: Target table name
        duration_ms: Query duration in milliseconds
    """
    db_query_latency_ms.labels(
        operation=operation,
        table=table,
        pod=_pod_name
    ).observe(duration_ms)


def record_cache_operation(operation: str, result: str, layer: str = "l1"):
    """Record cache operation.
    
    Args:
        operation: Cache operation (get, set, delete, etc.)
        result: Result (hit, miss, error)
        layer: Cache layer (l1=memory, l2=redis, l3=sqlite)
    """
    cache_operations.labels(
        operation=operation,
        result=result,
        layer=layer,
        pod=_pod_name
    ).inc()


# ============================================================================
# Metrics Export
# ============================================================================

def get_metrics_registry():
    """Get the custom metrics registry for exposition."""
    return _custom_registry


def generate_metrics():
    """Generate latest metrics output in Prometheus format."""
    if not PROMETHEUS_AVAILABLE:
        return b""
    return generate_latest(_custom_registry)


# Auto-detect pod name from environment (K8s downward API)
def auto_detect_pod_name():
    """Attempt to auto-detect pod name from K8s environment."""
    import os
    
    # K8s sets HOSTNAME to pod name
    hostname = os.environ.get("HOSTNAME", "")
    if hostname:
        set_pod_name(hostname)
        return
    
    # Fallback to POD_NAME env var
    pod_name = os.environ.get("POD_NAME", "")
    if pod_name:
        set_pod_name(pod_name)
        return
    
    # Final fallback: use node name
    node_name = os.environ.get("NODE_NAME", "unknown")
    set_pod_name(node_name)


# Auto-detect on module import
auto_detect_pod_name()

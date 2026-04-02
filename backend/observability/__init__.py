"""BharatMarket AI Observability Package.

Provides OpenTelemetry-based tracing, structured logging, and request correlation.
"""

from .tracing import (
    BharatMarketTracer,
    RequestContext,
    generate_request_id,
    get_request_id,
    log_cache_operation,
    log_db_query,
    log_transaction_end,
    log_transaction_start,
    request_id_var,
    set_request_id,
    traced_cache_operation,
    traced_db_operation,
    tracer,
)

__all__ = [
    "BharatMarketTracer",
    "RequestContext",
    "generate_request_id",
    "get_request_id",
    "log_cache_operation",
    "log_db_query",
    "log_transaction_end",
    "log_transaction_start",
    "request_id_var",
    "set_request_id",
    "traced_cache_operation",
    "traced_db_operation",
    "tracer",
]

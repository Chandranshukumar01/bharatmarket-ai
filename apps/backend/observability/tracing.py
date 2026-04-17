"""OpenTelemetry-based observability infrastructure for BharatMarket AI.

2026 Industry Standard Implementation:
- Distributed tracing with OpenTelemetry
- Request ID propagation across async boundaries
- DB query and cache operation tracing
- ContextVar-based request correlation
"""

import logging
import uuid
from contextvars import ContextVar
from typing import Any, Callable, Dict, Optional
from functools import wraps

# Context variable for request ID propagation
request_id_var: ContextVar[str] = ContextVar('request_id', default='')

logger = logging.getLogger(__name__)


class BharatMarketTracer:
    """
    Unified tracing for all async flows in BharatMarket AI.
    
    Industry 2026 Best Practices:
    1. Start Simple: Automatic instrumentation + manual spans where needed
    2. Add Business Context: user IDs, tenant IDs, request IDs
    3. Be Consistent: Follow semantic conventions
    4. Minimize Impact: Use sampling for high-volume operations
    """
    
    def __init__(self, service_name: str = "bharatmarket-ai"):
        self.service_name = service_name
        self._initialized = False
        self._tracer = None
        
    def initialize(self):
        """Initialize OpenTelemetry tracer with OTLP export."""
        if self._initialized:
            return
            
        try:
            from opentelemetry import trace
            from opentelemetry.sdk.trace import TracerProvider
            from opentelemetry.sdk.trace.export import BatchSpanProcessor
            from opentelemetry.sdk.resources import Resource
            
            # Create resource with service name
            resource = Resource.create({
                "service.name": self.service_name,
                "service.version": "2026.1.0",
                "deployment.environment": "production"
            })
            
            # Initialize provider
            provider = TracerProvider(resource=resource)
            
            # Add console exporter for local development
            from opentelemetry.sdk.trace.export import ConsoleSpanExporter
            console_processor = BatchSpanProcessor(ConsoleSpanExporter())
            provider.add_span_processor(console_processor)
            
            # Try to add OTLP exporter if available
            try:
                from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
                otlp_processor = BatchSpanProcessor(
                    OTLPSpanExporter(endpoint="http://localhost:4317")
                )
                provider.add_span_processor(otlp_processor)
            except Exception:
                pass  # OTLP not available, console only
            
            trace.set_tracer_provider(provider)
            self._tracer = trace.get_tracer(__name__)
            self._initialized = True
            
        except ImportError:
            logger.warning("OpenTelemetry not available, tracing disabled")
            self._tracer = None
    
    def trace_db_operation(self, operation: str, table: str, session_id: str):
        """
        Trace database operation with session correlation.
        
        Args:
            operation: SQL operation (SELECT, INSERT, UPDATE, DELETE)
            table: Target table name
            session_id: Database session identifier
        """
        if not self._tracer:
            return self._NoOpSpan()
            
        with self._tracer.start_as_current_span(
            f"db.{operation.lower()}",
            attributes={
                "db.system": "postgresql",
                "db.operation": operation,
                "db.sql.table": table,
                "db.session_id": session_id[:16],
                "request.id": request_id_var.get(),
            }
        ) as span:
            return span
    
    def trace_cache_operation(
        self, 
        operation: str, 
        key: str,
        result: Optional[str] = None
    ):
        """
        Trace cache operation with hit/miss tracking.
        
        Args:
            operation: cache operation (get, set, delete)
            key: Cache key (truncated for cardinality)
            result: hit, miss, or error
        """
        if not self._tracer:
            return self._NoOpSpan()
            
        # Truncate key to prevent high cardinality
        truncated_key = key[:50] if len(key) > 50 else key
        
        with self._tracer.start_as_current_span(
            f"cache.{operation}",
            attributes={
                "cache.operation": operation,
                "cache.key": truncated_key,
                "cache.result": result or "unknown",
                "request.id": request_id_var.get(),
            }
        ) as span:
            return span
    
    def trace_transaction(self, operation: str, business_id: Optional[str] = None):
        """Trace business transaction."""
        if not self._tracer:
            return self._NoOpSpan()
            
        attributes = {
            "transaction.operation": operation,
            "request.id": request_id_var.get(),
        }
        if business_id:
            attributes["business.id"] = business_id
            
        with self._tracer.start_as_current_span(
            f"transaction.{operation}",
            attributes=attributes
        ) as span:
            return span
    
    class _NoOpSpan:
        """No-op span for when tracing is disabled."""
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def set_attribute(self, *args):
            pass
        def set_status(self, *args):
            pass
        def record_exception(self, *args):
            pass


# Global tracer instance
tracer = BharatMarketTracer()


def get_request_id() -> str:
    """Get current request ID from context."""
    return request_id_var.get()


def set_request_id(request_id: str):
    """Set request ID in context."""
    request_id_var.set(request_id)


def generate_request_id() -> str:
    """Generate new request ID."""
    return str(uuid.uuid4())


def traced_db_operation(operation: str, table: str):
    """Decorator to trace database operations."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            session_id = str(uuid.uuid4())[:8]
            with tracer.trace_db_operation(operation, table, session_id):
                return await func(*args, **kwargs)
        return wrapper
    return decorator


def traced_cache_operation(operation: str):
    """Decorator to trace cache operations."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Extract key from first argument or kwargs
            key = str(args[0]) if args else kwargs.get('key', 'unknown')
            
            try:
                result = await func(*args, **kwargs)
                result_type = "hit" if result else "miss"
                with tracer.trace_cache_operation(operation, key, result_type):
                    pass
                return result
            except Exception as e:
                with tracer.trace_cache_operation(operation, key, "error"):
                    pass
                raise
        return wrapper
    return decorator


class RequestContext:
    """
    Context manager for request-scoped tracing.
    
    Usage:
        async with RequestContext(request):
            # All operations within have the same request ID
            await process_request()
    """
    
    def __init__(self, request: Any):
        self.request = request
        self.request_id = None
        self.token = None
        
    async def __aenter__(self):
        # Extract or generate request ID
        if hasattr(self.request, 'headers'):
            self.request_id = self.request.headers.get('X-Request-ID')
        if not self.request_id:
            self.request_id = generate_request_id()
            
        # Set in context variable
        self.token = request_id_var.set(self.request_id)
        
        # Initialize tracer
        tracer.initialize()
        
        logger.debug(f"Request context started: {self.request_id}")
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        # Reset context variable
        if self.token:
            request_id_var.reset(self.token)
            
        if exc_val:
            logger.error(f"Request {self.request_id} failed: {exc_val}")
        else:
            logger.debug(f"Request context ended: {self.request_id}")


def log_db_query(
    operation: str,
    table: str,
    duration_ms: float,
    row_count: int = 0,
    error: Optional[str] = None
):
    """Structured logging for database queries."""
    log_data = {
        "event": "db_query",
        "operation": operation,
        "table": table,
        "duration_ms": round(duration_ms, 2),
        "row_count": row_count,
        "request_id": get_request_id(),
    }
    
    if error:
        log_data["error"] = error
        logger.error(f"DB query failed: {log_data}")
    else:
        logger.debug(f"DB query: {log_data}")


def log_cache_operation(
    operation: str,
    key: str,
    result: str,  # hit, miss, error
    duration_ms: Optional[float] = None
):
    """Structured logging for cache operations."""
    log_data = {
        "event": "cache_operation",
        "operation": operation,
        "key": key[:50],  # Truncate
        "result": result,
        "request_id": get_request_id(),
    }
    
    if duration_ms:
        log_data["duration_ms"] = round(duration_ms, 2)
        
    if result == "error":
        logger.error(f"Cache operation failed: {log_data}")
    else:
        logger.debug(f"Cache operation: {log_data}")


def log_transaction_start(operation: str, business_id: Optional[str] = None):
    """Log transaction start."""
    log_data = {
        "event": "transaction_start",
        "operation": operation,
        "request_id": get_request_id(),
    }
    if business_id:
        log_data["business_id"] = business_id
    logger.info(f"Transaction started: {log_data}")


def log_transaction_end(
    operation: str,
    success: bool,
    duration_ms: float,
    business_id: Optional[str] = None
):
    """Log transaction completion."""
    log_data = {
        "event": "transaction_end",
        "operation": operation,
        "success": success,
        "duration_ms": round(duration_ms, 2),
        "request_id": get_request_id(),
    }
    if business_id:
        log_data["business_id"] = business_id
        
    if success:
        logger.info(f"Transaction completed: {log_data}")
    else:
        logger.error(f"Transaction failed: {log_data}")

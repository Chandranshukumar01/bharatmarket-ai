"""Structured logging with request ID tracing.

2026 P1 UPGRADE: Production-grade observability with request correlation.
"""

import time
import uuid
import logging
from contextvars import ContextVar
from typing import Optional, Dict, Any
from functools import wraps

# Context variable to store request ID across async calls
request_id_context: ContextVar[str] = ContextVar('request_id', default='')

logger = logging.getLogger(__name__)


class StructuredLogger:
    """Production-grade structured logger with request ID correlation."""
    
    def __init__(self, name: str):
        self.logger = logging.getLogger(name)
    
    def _get_request_id(self) -> str:
        """Get current request ID from context."""
        return request_id_context.get() or 'no-request-id'
    
    def _format_log(self, message: str, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Format log entry with standard fields."""
        log_entry = {
            'request_id': self._get_request_id(),
            'timestamp': time.time(),
            'message': message,
        }
        if extra:
            log_entry.update(extra)
        return log_entry
    
    def info(self, message: str, extra: Optional[Dict[str, Any]] = None):
        """Log info with structured data."""
        self.logger.info(self._format_log(message, extra))
    
    def warning(self, message: str, extra: Optional[Dict[str, Any]] = None):
        """Log warning with structured data."""
        self.logger.warning(self._format_log(message, extra))
    
    def error(self, message: str, extra: Optional[Dict[str, Any]] = None, exc_info=False):
        """Log error with structured data."""
        self.logger.error(self._format_log(message, extra), exc_info=exc_info)
    
    def debug(self, message: str, extra: Optional[Dict[str, Any]] = None):
        """Log debug with structured data."""
        self.logger.debug(self._format_log(message, extra))


def set_request_id(request_id: Optional[str] = None) -> str:
    """Set request ID in context. Returns the ID."""
    rid = request_id or str(uuid.uuid4())
    request_id_context.set(rid)
    return rid


def get_request_id() -> str:
    """Get current request ID from context."""
    return request_id_context.get() or 'no-request-id'


def log_request_metrics(
    path: str,
    method: str,
    status_code: int,
    latency_ms: float,
    extra: Optional[Dict[str, Any]] = None
):
    """Log standardized request metrics."""
    metrics = {
        'path': path,
        'method': method,
        'status_code': status_code,
        'latency_ms': round(latency_ms, 2),
        'request_id': get_request_id(),
    }
    if extra:
        metrics.update(extra)
    
    logger.info({
        'type': 'request_metrics',
        **metrics
    })


def with_request_id(func):
    """Decorator to ensure request ID is set for function execution."""
    @wraps(func)
    async def async_wrapper(*args, **kwargs):
        if not request_id_context.get():
            set_request_id()
        return await func(*args, **kwargs)
    
    @wraps(func)
    def sync_wrapper(*args, **kwargs):
        if not request_id_context.get():
            set_request_id()
        return func(*args, **kwargs)
    
    # Return appropriate wrapper based on function type
    import asyncio
    if asyncio.iscoroutinefunction(func):
        return async_wrapper
    return sync_wrapper


class Timer:
    """Context manager for timing operations with structured logging."""
    
    def __init__(self, operation: str, logger: Optional[StructuredLogger] = None):
        self.operation = operation
        self.logger = logger or StructuredLogger('timer')
        self.start_time: Optional[float] = None
        self.elapsed_ms: Optional[float] = None
    
    def __enter__(self):
        self.start_time = time.time()
        self.logger.info(f"{self.operation} started")
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.elapsed_ms = (time.time() - self.start_time) * 1000
        
        if exc_type:
            self.logger.error(
                f"{self.operation} failed",
                extra={'elapsed_ms': round(self.elapsed_ms, 2), 'error': str(exc_val)},
                exc_info=True
            )
        else:
            self.logger.info(
                f"{self.operation} completed",
                extra={'elapsed_ms': round(self.elapsed_ms, 2)}
            )
        
        return False  # Don't suppress exceptions

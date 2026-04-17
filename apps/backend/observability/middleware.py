"""Request ID middleware for observability.

Injects request ID into all incoming requests for distributed tracing.
Propagates request ID through response headers for client correlation.
"""

import time
import logging
from starlette.datastructures import MutableHeaders

from backend.observability import (
    generate_request_id,
    get_request_id,
    request_id_var,
    set_request_id,
)
from backend.observability.auto_instrumentation import get_current_trace_id


class RequestIDMiddleware:
    """
    Inject and propagate request ID for distributed tracing.
    
    2026 ASGI Rewrite: Bypasses BaseHTTPMiddleware for maximum throughput.
    Uses light dictionary lookups on raw ASGI scope instead of constructing Request objects.
    """
    
    def __init__(self, app):
        self.app = app
        
    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
            
        # Fast header extraction from ASGI scope
        request_id = None
        for k, v in scope.get("headers", []):
            if k == b"x-request-id":
                request_id = v.decode("latin-1")
                break
                
        if not request_id:
            request_id = generate_request_id()
            
        # Store in context variable
        token = request_id_var.set(request_id)
        
        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                # Only inject header when we start sending response
                headers = MutableHeaders(scope=message)
                headers.append("x-request-id", request_id)
            await send(message)
            
        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            request_id_var.reset(token)


class LoggingMiddleware:
    """
    Log all requests with structured logging.
    
    2026 ASGI Rewrite: Pure ASGI implementation preventing object allocation overhead.
    """
    
    def __init__(self, app):
        self.app = app
        self.logger = logging.getLogger(__name__)
        
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
            
        start_time = time.time()
        status_code = [500]  # Array used to mutate within closure
        
        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                status_code[0] = message.get("status", 500)
            await send(message)
            
        try:
            await self.app(scope, receive, send_wrapper)
        except Exception:
            status_code[0] = 500
            raise
        finally:
            duration_ms = (time.time() - start_time) * 1000
            
            # Fast raw path extraction
            path = scope.get("path", "")
            if scope.get("query_string"):
                path += "?" + scope["query_string"].decode("latin-1")
                
            log_data = {
                "event": "http_request",
                "method": scope.get("method", ""),
                "path": path,
                "status_code": status_code[0],
                "duration_ms": round(duration_ms, 2),
                "request_id": get_request_id(),
                "trace_id": get_current_trace_id(),  # OpenTelemetry trace correlation
            }
            
            if status_code[0] >= 500:
                self.logger.error(f"HTTP request failed: {log_data}")
            elif status_code[0] >= 400:
                self.logger.warning(f"HTTP request warning: {log_data}")
            else:
                self.logger.info(f"HTTP request: {log_data}")

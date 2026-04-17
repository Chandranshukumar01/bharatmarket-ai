"""eBPF profiling integration for BharatMarket AI.

This module provides:
1. Continuous CPU profiling (Parca)
2. Application-level profiling endpoints (pprof)
3. Pixie integration hooks
"""

import os
import time
import logging
from typing import Optional, Dict, Any
from functools import wraps

logger = logging.getLogger(__name__)

# Check if profiling is available
try:
    import pprof
    PPROF_AVAILABLE = True
except ImportError:
    PPROF_AVAILABLE = False


class ProfilingManager:
    """Manages eBPF profiling integration.
    
    Provides:
    - CPU profiling endpoints for Parca scraping
    - Memory profiling data
    - Block/mutex profiling for Go-style contention analysis
    """
    
    _instance: Optional['ProfilingManager'] = None
    _initialized = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        self._enabled = False
        self._cpu_profile_data: Dict[str, Any] = {}
        self._memory_profile_data: Dict[str, Any] = {}
        self._start_time = time.time()
        self._initialized = True
    
    def initialize(self, enabled: bool = True) -> bool:
        """Initialize profiling.
        
        Args:
            enabled: Whether to enable profiling endpoints
        
        Returns:
            True if initialized successfully
        """
        self._enabled = enabled
        
        if not enabled:
            logger.info("Profiling disabled")
            return True
        
        try:
            # Check if running in Kubernetes with Parca
            pod_name = os.environ.get("HOSTNAME", "")
            if pod_name:
                logger.info(f"Profiling initialized for pod: {pod_name}")
            
            logger.info(
                "Profiling enabled - Parca can scrape from /debug/pprof endpoints"
            )
            return True
            
        except Exception as e:
            logger.warning(f"Failed to initialize profiling: {e}")
            return False
    
    def get_cpu_profile(self) -> bytes:
        """Get current CPU profile data.
        
        Returns:
            pprof-formatted profile data
        """
        if not self._enabled:
            return b""
        
        # Placeholder: Real implementation would use pprof library
        # For Python, we'd use packages like py-spy or yappi
        return b"# CPU profile not yet implemented for Python"
    
    def get_memory_profile(self) -> bytes:
        """Get current memory profile data.
        
        Returns:
            pprof-formatted heap profile
        """
        if not self._enabled:
            return b""
        
        try:
            import tracemalloc
            if not tracemalloc.is_tracing():
                tracemalloc.start()
            
            snapshot = tracemalloc.take_snapshot()
            top_stats = snapshot.statistics('lineno')[:10]
            
            # Format as simple text (not real pprof format)
            output = ["# Memory Profile (Top 10):"]
            for i, stat in enumerate(top_stats):
                output.append(f"#{i+1}: {stat.traceback.format()[-1]}")
                output.append(f"   Size: {stat.size / 1024:.1f} KiB, Count: {stat.count}")
            
            return "\n".join(output).encode()
            
        except Exception as e:
            logger.warning(f"Failed to capture memory profile: {e}")
            return b""
    
    def get_block_profile(self) -> bytes:
        """Get blocking/contention profile.
        
        Returns:
            Profile data showing blocking operations
        """
        return b"# Block profiling requires asyncio monitoring integration"
    
    def is_enabled(self) -> bool:
        """Check if profiling is enabled."""
        return self._enabled
    
    def get_stats(self) -> Dict[str, Any]:
        """Get profiling statistics."""
        return {
            "enabled": self._enabled,
            "uptime_seconds": time.time() - self._start_time,
            "pod_name": os.environ.get("HOSTNAME", "unknown"),
        }


# Global instance
profiling_manager = ProfilingManager()


def profile_endpoint(func):
    """Decorator to profile specific endpoints.
    
    Usage:
        @profile_endpoint
        async def expensive_endpoint():
            # ... heavy computation
    """
    @wraps(func)
    async def wrapper(*args, **kwargs):
        if not profiling_manager.is_enabled():
            return await func(*args, **kwargs)
        
        start = time.perf_counter()
        try:
            return await func(*args, **kwargs)
        finally:
            duration = time.perf_counter() - start
            # Could send to custom metrics or Parca
            logger.debug(f"Endpoint profiled: {func.__name__} took {duration:.3f}s")
    
    return wrapper


def get_pprof_endpoints():
    """Get FastAPI routes for pprof endpoints.
    
    Returns:
        List of route tuples: (path, method, handler)
    """
    from starlette.responses import Response, PlainTextResponse
    
    async def cpu_profile():
        data = profiling_manager.get_cpu_profile()
        return Response(content=data, media_type="application/octet-stream")
    
    async def memory_profile():
        data = profiling_manager.get_memory_profile()
        return PlainTextResponse(content=data.decode())
    
    async def block_profile():
        data = profiling_manager.get_block_profile()
        return Response(content=data, media_type="application/octet-stream")
    
    async def profile_index():
        """Index of available profiles."""
        return PlainTextResponse(content="""
        <html>
        <head><title>BharatMarket AI Profiling</title></head>
        <body>
        <h1>BharatMarket AI Profiling Endpoints</h1>
        <ul>
        <li><a href="/debug/pprof/profile">CPU Profile</a></li>
        <li><a href="/debug/pprof/heap">Heap Profile</a></li>
        <li><a href="/debug/pprof/block">Block Profile</a></li>
        <li><a href="/debug/pprof/mutex">Mutex Profile</a></li>
        </ul>
        <p><strong>Note:</strong> Real pprof data requires py-spy or similar profiler.</p>
        </body>
        </html>
        """)
    
    return [
        ("/debug/pprof/", "GET", profile_index),
        ("/debug/pprof/profile", "GET", cpu_profile),
        ("/debug/pprof/heap", "GET", memory_profile),
        ("/debug/pprof/block", "GET", block_profile),
        ("/debug/pprof/mutex", "GET", block_profile),  # Reuse for now
    ]

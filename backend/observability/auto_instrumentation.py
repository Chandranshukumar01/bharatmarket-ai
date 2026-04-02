"""OpenTelemetry auto-instrumentation for BharatMarket AI.

This module provides comprehensive distributed tracing with automatic
instrumentation for FastAPI, Redis, HTTPX, SQLAlchemy, and asyncpg.
"""

import os
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# OpenTelemetry imports with graceful degradation
try:
    from opentelemetry import trace
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
    from opentelemetry.sdk.resources import Resource, SERVICE_NAME, SERVICE_VERSION, DEPLOYMENT_ENVIRONMENT
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
    OTEL_AVAILABLE = True
except ImportError as e:
    logger.warning(f"OpenTelemetry SDK not available: {e}")
    OTEL_AVAILABLE = False
    trace = None
    TracerProvider = None
    BatchSpanProcessor = None
    Resource = None
    SERVICE_NAME = None
    SERVICE_VERSION = None
    DEPLOYMENT_ENVIRONMENT = None
    OTLPSpanExporter = None
    TraceContextTextMapPropagator = None

# Instrumentation imports
try:
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    FASTAPI_INSTRUMENTOR_AVAILABLE = True
except ImportError:
    logger.debug("FastAPIInstrumentor not available")
    FastAPIInstrumentor = None
    FASTAPI_INSTRUMENTOR_AVAILABLE = False

try:
    from opentelemetry.instrumentation.redis import RedisInstrumentor
    REDIS_INSTRUMENTOR_AVAILABLE = True
except ImportError:
    logger.debug("RedisInstrumentor not available")
    RedisInstrumentor = None
    REDIS_INSTRUMENTOR_AVAILABLE = False

try:
    from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
    HTTPX_INSTRUMENTOR_AVAILABLE = True
except ImportError:
    logger.debug("HTTPXInstrumentor not available")
    HTTPXClientInstrumentor = None
    HTTPX_INSTRUMENTOR_AVAILABLE = False

try:
    from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
    SQLALCHEMY_INSTRUMENTOR_AVAILABLE = True
except ImportError:
    logger.debug("SQLAlchemyInstrumentor not available")
    SQLAlchemyInstrumentor = None
    SQLALCHEMY_INSTRUMENTOR_AVAILABLE = False

try:
    from opentelemetry.instrumentation.asyncpg import AsyncPGInstrumentor
    ASYNCPG_INSTRUMENTOR_AVAILABLE = True
except ImportError:
    logger.debug("AsyncPGInstrumentor not available")
    AsyncPGInstrumentor = None
    ASYNCPG_INSTRUMENTOR_AVAILABLE = False


class AutoInstrumentation:
    """Manages OpenTelemetry auto-instrumentation for all components."""
    
    _instance: Optional['AutoInstrumentation'] = None
    _initialized = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        self._tracer_provider = None
        self._tracer = None
        self._initialized = True
    
    def initialize(
        self,
        service_name: str = "bharatmarket-ai",
        service_version: str = "0.1.0",
        environment: str = "production",
        otlp_endpoint: str = None,
        sample_rate: float = 0.1
    ) -> bool:
        """Initialize OpenTelemetry with auto-instrumentation.
        
        Args:
            service_name: Service name for traces
            service_version: Service version
            environment: Deployment environment
            otlp_endpoint: OTLP collector endpoint (default: otel-collector.monitoring.svc:4317)
            sample_rate: Trace sampling rate (0.0-1.0)
        
        Returns:
            True if initialization successful, False otherwise
        """
        if not OTEL_AVAILABLE:
            logger.warning("OpenTelemetry SDK not available, skipping initialization")
            return False
        
        try:
            # Determine OTLP endpoint
            if otlp_endpoint is None:
                otlp_endpoint = os.environ.get(
                    "OTEL_EXPORTER_OTLP_ENDPOINT",
                    "http://otel-collector.monitoring.svc.cluster.local:4317"
                )
            
            # Create resource
            resource = Resource.create({
                SERVICE_NAME: service_name,
                SERVICE_VERSION: service_version,
                DEPLOYMENT_ENVIRONMENT: environment,
                "service.namespace": "bharatmarket",
                "host.name": os.environ.get("HOSTNAME", "unknown"),
            })
            
            # Create tracer provider
            self._tracer_provider = TracerProvider(resource=resource)
            
            # Add OTLP exporter
            try:
                otlp_exporter = OTLPSpanExporter(endpoint=otlp_endpoint, insecure=True)
                span_processor = BatchSpanProcessor(
                    otlp_exporter,
                    max_queue_size=2048,
                    max_export_batch_size=512,
                    schedule_delay_millis=5000
                )
                self._tracer_provider.add_span_processor(span_processor)
                logger.info(f"OTLP exporter configured: {otlp_endpoint}")
            except Exception as e:
                logger.warning(f"Failed to configure OTLP exporter: {e}")
            
            # Set global tracer provider
            trace.set_tracer_provider(self._tracer_provider)
            self._tracer = trace.get_tracer(__name__)
            
            # Set sampling rate via environment variable if not already set
            if "OTEL_TRACES_SAMPLER" not in os.environ:
                os.environ["OTEL_TRACES_SAMPLER"] = "traceidratio"
                os.environ["OTEL_TRACES_SAMPLER_ARG"] = str(sample_rate)
            
            logger.info(
                f"OpenTelemetry initialized: service={service_name}, "
                f"environment={environment}, sample_rate={sample_rate}"
            )
            return True
            
        except Exception as e:
            logger.error(f"Failed to initialize OpenTelemetry: {e}")
            return False
    
    def instrument_fastapi(self, app):
        """Instrument FastAPI application.
        
        Args:
            app: FastAPI application instance
        """
        if not FASTAPI_INSTRUMENTOR_AVAILABLE or not self._tracer_provider:
            logger.debug("FastAPI instrumentation skipped (not available)")
            return
        
        try:
            FastAPIInstrumentor.instrument_app(
                app,
                excluded_urls="/health,/health/.*,/ping,/metrics"
            )
            logger.info("FastAPI auto-instrumented")
        except Exception as e:
            logger.warning(f"Failed to instrument FastAPI: {e}")
    
    def instrument_redis(self):
        """Instrument Redis client."""
        if not REDIS_INSTRUMENTOR_AVAILABLE or not self._tracer_provider:
            logger.debug("Redis instrumentation skipped (not available)")
            return
        
        try:
            RedisInstrumentor().instrument()
            logger.info("Redis auto-instrumented")
        except Exception as e:
            logger.warning(f"Failed to instrument Redis: {e}")
    
    def instrument_httpx(self):
        """Instrument HTTPX client."""
        if not HTTPX_INSTRUMENTOR_AVAILABLE or not self._tracer_provider:
            logger.debug("HTTPX instrumentation skipped (not available)")
            return
        
        try:
            HTTPXClientInstrumentor().instrument()
            logger.info("HTTPX auto-instrumented")
        except Exception as e:
            logger.warning(f"Failed to instrument HTTPX: {e}")
    
    def instrument_sqlalchemy(self, engine=None):
        """Instrument SQLAlchemy.
        
        Args:
            engine: SQLAlchemy engine instance (optional)
        """
        if not SQLALCHEMY_INSTRUMENTOR_AVAILABLE or not self._tracer_provider:
            logger.debug("SQLAlchemy instrumentation skipped (not available)")
            return
        
        try:
            if engine:
                SQLAlchemyInstrumentor().instrument(engine=engine)
            else:
                SQLAlchemyInstrumentor().instrument()
            logger.info("SQLAlchemy auto-instrumented")
        except Exception as e:
            logger.warning(f"Failed to instrument SQLAlchemy: {e}")
    
    def instrument_asyncpg(self):
        """Instrument asyncpg."""
        if not ASYNCPG_INSTRUMENTOR_AVAILABLE or not self._tracer_provider:
            logger.debug("AsyncPG instrumentation skipped (not available)")
            return
        
        try:
            AsyncPGInstrumentor().instrument()
            logger.info("AsyncPG auto-instrumented")
        except Exception as e:
            logger.warning(f"Failed to instrument AsyncPG: {e}")
    
    def instrument_all(self, app=None, sqlalchemy_engine=None):
        """Instrument all available components.
        
        Args:
            app: FastAPI application instance
            sqlalchemy_engine: SQLAlchemy engine instance
        """
        if app:
            self.instrument_fastapi(app)
        
        self.instrument_redis()
        self.instrument_httpx()
        self.instrument_sqlalchemy(sqlalchemy_engine)
        self.instrument_asyncpg()
        
        logger.info("OpenTelemetry auto-instrumentation complete")
    
    def get_tracer(self):
        """Get the tracer instance."""
        return self._tracer
    
    def get_current_span(self):
        """Get the current span."""
        if not OTEL_AVAILABLE:
            return None
        return trace.get_current_span()
    
    def get_trace_id(self) -> Optional[str]:
        """Get the current trace ID as hex string."""
        span = self.get_current_span()
        if span:
            ctx = span.get_span_context()
            if ctx:
                return format(ctx.trace_id, "032x")
        return None
    
    def shutdown(self):
        """Gracefully shutdown the tracer provider."""
        if self._tracer_provider:
            try:
                self._tracer_provider.shutdown()
                logger.info("OpenTelemetry tracer provider shutdown")
            except Exception as e:
                logger.warning(f"Error during OpenTelemetry shutdown: {e}")


# Global instance
auto_instrumentation = AutoInstrumentation()


def get_tracer():
    """Get the global tracer."""
    return auto_instrumentation.get_tracer()


def get_current_trace_id() -> Optional[str]:
    """Get the current trace ID."""
    return auto_instrumentation.get_trace_id()

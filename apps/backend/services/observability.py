"""OpenTelemetry observability stack implementation."""

import uuid
import platform
from opentelemetry import trace, metrics
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource, SERVICE_NAME, SERVICE_VERSION
import logging

logger = logging.getLogger(__name__)

# FastAPI instrumentation is optional (may not be installed in test environments)
try:
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    _FASTAPI_INSTRUMENTATION_AVAILABLE = True
except ImportError:
    _FASTAPI_INSTRUMENTATION_AVAILABLE = False
    FastAPIInstrumentor = None


class ObservabilityStack:
    """Centralized observability with OpenTelemetry v1.38.0 semantic conventions."""
    
    # OpenTelemetry version constants
    OTEL_SEMANTIC_VERSION = "1.38.0"
    OTLP_VERSION = "1.9.0"
    
    def __init__(self, service_name: str = "bharatmarket-api", 
                 otlp_endpoint: str = "http://localhost:4317",
                 cloud_provider: str = "gcp",
                 cloud_region: str = "asia-south1",
                 environment: str = "production"):
        self.service_name = service_name
        self.otlp_endpoint = otlp_endpoint
        self.cloud_provider = cloud_provider
        self.cloud_region = cloud_region
        self.environment = environment
        self._tracer_provider = None
        self._meter_provider = None
        self._instance_id = str(uuid.uuid4())
    
    def get_resource_attributes(self) -> dict:
        """Get OTel v1.38 semantic convention resource attributes."""
        return {
            SERVICE_NAME: self.service_name,
            SERVICE_VERSION: "0.1.0",
            "deployment.environment": self.environment,
            "cloud.provider": self.cloud_provider,
            "cloud.region": self.cloud_region,
            "service.instance.id": self._instance_id,
            "host.name": platform.node(),
        }
    
    def get_span_attributes(self, span_name: str = None) -> dict:
        """Get OTel v1.38 semantic convention span attributes."""
        attrs = {
            "otel.semantic.version": self.OTEL_SEMANTIC_VERSION,
            "otlp.version": self.OTLP_VERSION,
        }
        if span_name:
            attrs["span.name"] = span_name
        return attrs
    
    def get_genai_span_attributes(self, model: str, input_tokens: int = 0, output_tokens: int = 0) -> dict:
        """OTel GenAI Semantic Conventions (experimental, v1.38+)."""
        return {
            "gen_ai.system": "google",
            "gen_ai.request.model": model,
            "gen_ai.usage.input_tokens": input_tokens,
            "gen_ai.usage.output_tokens": output_tokens,
            "ai.content_labeled": True,  # IT Rules 2026 compliance
        }
    
    def is_initialized(self) -> bool:
        """Check if observability stack is initialized."""
        return self._tracer_provider is not None
    
    def initialize(self) -> bool:
        """Initialize OpenTelemetry with v1.38 semantic conventions."""
        try:
            # Resource with OTel v1.38 semantic convention attributes
            resource = Resource.create(self.get_resource_attributes())
            
            # Traces
            span_exporter = OTLPSpanExporter(endpoint=self.otlp_endpoint)
            span_processor = BatchSpanProcessor(span_exporter)
            
            self._tracer_provider = TracerProvider(resource=resource)
            self._tracer_provider.add_span_processor(span_processor)
            trace.set_tracer_provider(self._tracer_provider)
            
            # Metrics
            metric_exporter = OTLPMetricExporter(endpoint=self.otlp_endpoint)
            metric_reader = PeriodicExportingMetricReader(metric_exporter)
            
            self._meter_provider = MeterProvider(
                resource=resource,
                metric_readers=[metric_reader]
            )
            metrics.set_meter_provider(self._meter_provider)
            
            logger.info(
                f"Observability stack initialized: endpoint={self.otlp_endpoint}, "
                f"otel_version={self.OTEL_SEMANTIC_VERSION}, "
                f"instance_id={self._instance_id}"
            )
            return True
            
        except Exception as e:
            logger.error(f"Failed to initialize observability: {e}")
            return False
    
    def instrument_fastapi(self, app):
        """Instrument FastAPI application."""
        if self._tracer_provider and _FASTAPI_INSTRUMENTATION_AVAILABLE:
            FastAPIInstrumentor.instrument_app(app)
            logger.info("FastAPI instrumented with OpenTelemetry")
    
    def shutdown(self):
        """Gracefully shutdown telemetry."""
        if self._tracer_provider:
            self._tracer_provider.shutdown()
        if self._meter_provider:
            self._meter_provider.shutdown()
        logger.info("Observability stack shutdown")


# Global instance (initialized in main.py)
observability = None

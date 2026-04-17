"""Tests for observability.py (backend/domain/common/observability.py).

OpenTelemetry observability stack implementation tests.
"""

import pytest
from unittest.mock import MagicMock, patch

from opentelemetry.sdk.resources import Resource

from backend.domain.common.observability import (
    ObservabilityStack,
    _FASTAPI_INSTRUMENTATION_AVAILABLE,
    observability,
)


@pytest.mark.unit
def test_observability_stack_init():
    """Test ObservabilityStack initialization."""
    stack = ObservabilityStack(
        service_name="test-service",
        otlp_endpoint="http://test:4317",
        cloud_provider="aws",
        cloud_region="us-east-1",
        environment="testing",
    )

    assert stack.service_name == "test-service"
    assert stack.otlp_endpoint == "http://test:4317"
    assert stack.cloud_provider == "aws"
    assert stack.cloud_region == "us-east-1"
    assert stack.environment == "testing"
    assert stack._tracer_provider is None
    assert stack._meter_provider is None


@pytest.mark.unit
def test_observability_stack_default_init():
    """Test ObservabilityStack with default values."""
    stack = ObservabilityStack()

    assert stack.service_name == "bharatmarket-api"
    assert stack.otlp_endpoint == "http://localhost:4317"
    assert stack.cloud_provider == "gcp"
    assert stack.cloud_region == "asia-south1"
    assert stack.environment == "production"


@pytest.mark.unit
def test_get_resource_attributes():
    """Test resource attributes generation."""
    stack = ObservabilityStack(
        service_name="test-api", environment="staging", cloud_provider="azure"
    )

    attrs = stack.get_resource_attributes()

    assert attrs["service.name"] == "test-api"
    assert attrs["deployment.environment"] == "staging"
    assert attrs["cloud.provider"] == "azure"
    assert "service.instance.id" in attrs
    assert "host.name" in attrs


@pytest.mark.unit
def test_get_span_attributes():
    """Test span attributes generation."""
    stack = ObservabilityStack()

    attrs = stack.get_span_attributes()

    assert attrs["otel.semantic.version"] == "1.38.0"
    assert attrs["otlp.version"] == "1.9.0"


@pytest.mark.unit
def test_get_span_attributes_with_name():
    """Test span attributes with span name."""
    stack = ObservabilityStack()

    attrs = stack.get_span_attributes("test-span")

    assert attrs["span.name"] == "test-span"
    assert attrs["otel.semantic.version"] == "1.38.0"


@pytest.mark.unit
def test_get_genai_span_attributes():
    """Test GenAI span attributes generation."""
    stack = ObservabilityStack()

    attrs = stack.get_genai_span_attributes(
        model="gemini-1.5-pro", input_tokens=1000, output_tokens=500
    )

    assert attrs["gen_ai.system"] == "google"
    assert attrs["gen_ai.request.model"] == "gemini-1.5-pro"
    assert attrs["gen_ai.usage.input_tokens"] == 1000
    assert attrs["gen_ai.usage.output_tokens"] == 500
    assert attrs["ai.content_labeled"] is True


@pytest.mark.unit
def test_is_initialized_false():
    """Test is_initialized returns False when not initialized."""
    stack = ObservabilityStack()

    assert stack.is_initialized() is False


@pytest.mark.unit
def test_is_initialized_true():
    """Test is_initialized returns True when initialized."""
    stack = ObservabilityStack()
    stack._tracer_provider = MagicMock()

    assert stack.is_initialized() is True


@pytest.mark.unit
def test_initialize_success():
    """Test successful initialization."""
    stack = ObservabilityStack()

    # Patch where used (observability module), not where defined
    with patch("backend.domain.common.observability.Resource") as mock_resource:
        with patch(
            "backend.domain.common.observability.OTLPSpanExporter"
        ) as mock_span_exp:
            with patch(
                "backend.domain.common.observability.BatchSpanProcessor"
            ) as mock_batch:
                with patch(
                    "backend.domain.common.observability.TracerProvider"
                ) as mock_tracer:
                    with patch(
                        "backend.domain.common.observability.OTLPMetricExporter"
                    ) as mock_metric_exp:
                        with patch(
                            "backend.domain.common.observability.PeriodicExportingMetricReader"
                        ) as mock_reader:
                            with patch(
                                "backend.domain.common.observability.MeterProvider"
                            ) as mock_meter:
                                # Set up all mock instances
                                mock_tracer_instance = MagicMock()
                                mock_meter_instance = MagicMock()
                                mock_tracer.return_value = mock_tracer_instance
                                mock_meter.return_value = mock_meter_instance
                                mock_span_exp.return_value = MagicMock()
                                mock_batch.return_value = MagicMock()
                                mock_metric_exp.return_value = MagicMock()
                                mock_reader.return_value = MagicMock()
                                mock_resource.create.return_value = MagicMock()

                                result = stack.initialize()

                                assert result is True
                                assert stack._tracer_provider == mock_tracer_instance
                                assert stack._meter_provider == mock_meter_instance


@pytest.mark.unit
def test_initialize_failure():
    """Test initialization failure handling."""
    stack = ObservabilityStack()

    # Patch Resource.create to raise exception
    with patch.object(Resource, "create", side_effect=Exception("Init failed")):
        result = stack.initialize()

        assert result is False


@pytest.mark.unit
def test_instrument_fastapi_not_available():
    """Test FastAPI instrumentation when not available."""
    stack = ObservabilityStack()
    stack._tracer_provider = MagicMock()

    with patch(
        "backend.domain.common.observability._FASTAPI_INSTRUMENTATION_AVAILABLE", False
    ):
        # Should not raise error
        stack.instrument_fastapi(MagicMock())


@pytest.mark.unit
def test_instrument_fastapi_not_initialized():
    """Test FastAPI instrumentation when not initialized."""
    stack = ObservabilityStack()

    # Should not raise error
    stack.instrument_fastapi(MagicMock())


@pytest.mark.unit
def test_shutdown():
    """Test graceful shutdown."""
    stack = ObservabilityStack()

    mock_tracer = MagicMock()
    mock_meter = MagicMock()
    stack._tracer_provider = mock_tracer
    stack._meter_provider = mock_meter

    stack.shutdown()

    mock_tracer.shutdown.assert_called_once()
    mock_meter.shutdown.assert_called_once()


@pytest.mark.unit
def test_shutdown_not_initialized():
    """Test shutdown when not initialized."""
    stack = ObservabilityStack()

    # Should not raise error
    stack.shutdown()


@pytest.mark.unit
def test_version_constants():
    """Test version constants are defined."""
    stack = ObservabilityStack()

    assert stack.OTEL_SEMANTIC_VERSION == "1.38.0"
    assert stack.OTLP_VERSION == "1.9.0"


@pytest.mark.unit
def test_fastapi_instrumentation_available():
    """Test FastAPI instrumentation availability flag."""
    assert isinstance(_FASTAPI_INSTRUMENTATION_AVAILABLE, bool)


@pytest.mark.unit
def test_global_observability_instance():
    """Test global observability instance exists."""
    # Global instance is initially None
    assert observability is None

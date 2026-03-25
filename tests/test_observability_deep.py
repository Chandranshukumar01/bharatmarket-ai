"""Deep behavioral tests for Observability - OpenTelemetry v1.38 Compliance.

Batch 4: 2026 Reliability & Safety
- OTel Semantic Conventions v1.38.0
- cloud.provider, cloud.region, service.instance.id attributes
- OTLP v1.9.0 serialization
"""

import pytest
import uuid
from unittest.mock import patch, MagicMock
from backend.services.observability import ObservabilityStack, observability


# =============================================================================
# OTel Version Constants Tests
# =============================================================================

def test_otel_semantic_version_constant():
    """
    Verify OTEL_SEMANTIC_VERSION is set to 1.38.0.
    """
    # Arrange
    stack = ObservabilityStack()
    
    # Assert
    assert stack.OTEL_SEMANTIC_VERSION == "1.38.0"


def test_otlp_version_constant():
    """
    Verify OTLP_VERSION is set to 1.9.0.
    """
    # Arrange
    stack = ObservabilityStack()
    
    # Assert
    assert stack.OTLP_VERSION == "1.9.0"


# =============================================================================
# Resource Attributes Tests (OTel v1.38 Semantic Conventions)
# =============================================================================

def test_resource_attributes_cloud_provider():
    """
    Verify cloud.provider attribute is present in resource attributes.
    """
    # Arrange
    stack = ObservabilityStack(cloud_provider="gcp")
    
    # Act
    attrs = stack.get_resource_attributes()
    
    # Assert
    assert "cloud.provider" in attrs
    assert attrs["cloud.provider"] == "gcp"


def test_resource_attributes_cloud_region():
    """
    Verify cloud.region attribute is present in resource attributes.
    """
    # Arrange
    stack = ObservabilityStack(cloud_region="asia-south1")
    
    # Act
    attrs = stack.get_resource_attributes()
    
    # Assert
    assert "cloud.region" in attrs
    assert attrs["cloud.region"] == "asia-south1"


def test_resource_attributes_service_instance_id():
    """
    Verify service.instance.id attribute is present and is valid UUID.
    """
    # Arrange
    stack = ObservabilityStack()
    
    # Act
    attrs = stack.get_resource_attributes()
    
    # Assert
    assert "service.instance.id" in attrs
    instance_id = attrs["service.instance.id"]
    
    # Verify UUID format
    try:
        uuid.UUID(instance_id)
        is_valid_uuid = True
    except ValueError:
        is_valid_uuid = False
    assert is_valid_uuid


def test_resource_attributes_deployment_environment():
    """
    Verify deployment.environment attribute is present.
    """
    # Arrange
    stack = ObservabilityStack(environment="production")
    
    # Act
    attrs = stack.get_resource_attributes()
    
    # Assert
    assert "deployment.environment" in attrs
    assert attrs["deployment.environment"] == "production"


def test_resource_attributes_host_name():
    """
    Verify host.name attribute is present.
    """
    # Arrange
    stack = ObservabilityStack()
    
    # Act
    attrs = stack.get_resource_attributes()
    
    # Assert
    assert "host.name" in attrs
    assert len(attrs["host.name"]) > 0


def test_resource_attributes_service_name():
    """
    Verify service.name attribute is present.
    """
    # Arrange
    stack = ObservabilityStack(service_name="test-service")
    
    # Act
    attrs = stack.get_resource_attributes()
    
    # Assert
    assert "service.name" in attrs
    assert attrs["service.name"] == "test-service"


def test_resource_attributes_service_version():
    """
    Verify service.version attribute is present.
    """
    # Arrange
    stack = ObservabilityStack()
    
    # Act
    attrs = stack.get_resource_attributes()
    
    # Assert
    assert "service.version" in attrs
    assert attrs["service.version"] == "0.1.0"


# =============================================================================
# Span Attributes Tests
# =============================================================================

def test_span_attributes_otel_version():
    """
    Verify span attributes include otel.semantic.version.
    """
    # Arrange
    stack = ObservabilityStack()
    
    # Act
    attrs = stack.get_span_attributes()
    
    # Assert
    assert "otel.semantic.version" in attrs
    assert attrs["otel.semantic.version"] == "1.38.0"


def test_span_attributes_otlp_version():
    """
    Verify span attributes include otlp.version.
    """
    # Arrange
    stack = ObservabilityStack()
    
    # Act
    attrs = stack.get_span_attributes()
    
    # Assert
    assert "otlp.version" in attrs
    assert attrs["otlp.version"] == "1.9.0"


def test_span_attributes_with_name():
    """
    Verify span attributes include span name when provided.
    """
    # Arrange
    stack = ObservabilityStack()
    
    # Act
    attrs = stack.get_span_attributes("test-span")
    
    # Assert
    assert "span.name" in attrs
    assert attrs["span.name"] == "test-span"


def test_span_attributes_without_name():
    """
    Verify span attributes exclude span name when not provided.
    """
    # Arrange
    stack = ObservabilityStack()
    
    # Act
    attrs = stack.get_span_attributes()
    
    # Assert
    assert "span.name" not in attrs


# =============================================================================
# Initialization Tests
# =============================================================================

def test_is_initialized_false_before_init():
    """
    Verify is_initialized returns False before initialization.
    """
    # Arrange
    stack = ObservabilityStack()
    
    # Assert
    assert stack.is_initialized() is False


@patch('backend.services.observability.trace')
@patch('backend.services.observability.metrics')
def test_initialize_success(mock_metrics, mock_trace):
    """
    Verify initialize returns True on success.
    """
    # Arrange
    stack = ObservabilityStack()
    
    # Act
    result = stack.initialize()
    
    # Assert
    assert result is True
    assert stack.is_initialized() is True


@patch('backend.services.observability.OTLPSpanExporter')
def test_initialize_failure(mock_exporter):
    """
    Verify initialize returns False on failure.
    """
    # Arrange
    mock_exporter.side_effect = Exception("Connection failed")
    stack = ObservabilityStack()
    
    # Act
    result = stack.initialize()
    
    # Assert
    assert result is False


# =============================================================================
# Cloud Provider Customization Tests
# =============================================================================

def test_cloud_provider_aws():
    """
    Verify cloud provider can be set to AWS.
    """
    # Arrange
    stack = ObservabilityStack(cloud_provider="aws", cloud_region="us-east-1")
    
    # Act
    attrs = stack.get_resource_attributes()
    
    # Assert
    assert attrs["cloud.provider"] == "aws"
    assert attrs["cloud.region"] == "us-east-1"


def test_cloud_provider_azure():
    """
    Verify cloud provider can be set to Azure.
    """
    # Arrange
    stack = ObservabilityStack(cloud_provider="azure", cloud_region="westus2")
    
    # Act
    attrs = stack.get_resource_attributes()
    
    # Assert
    assert attrs["cloud.provider"] == "azure"
    assert attrs["cloud.region"] == "westus2"


def test_environment_staging():
    """
    Verify environment can be set to staging.
    """
    # Arrange
    stack = ObservabilityStack(environment="staging")
    
    # Act
    attrs = stack.get_resource_attributes()
    
    # Assert
    assert attrs["deployment.environment"] == "staging"


def test_environment_development():
    """
    Verify environment can be set to development.
    """
    # Arrange
    stack = ObservabilityStack(environment="development")
    
    # Act
    attrs = stack.get_resource_attributes()
    
    # Assert
    assert attrs["deployment.environment"] == "development"


# =============================================================================
# Instance ID Tests
# =============================================================================

def test_instance_id_unique_per_instance():
    """
    Verify each ObservabilityStack instance has unique instance ID.
    """
    # Arrange
    stack1 = ObservabilityStack()
    stack2 = ObservabilityStack()
    
    # Act
    id1 = stack1.get_resource_attributes()["service.instance.id"]
    id2 = stack2.get_resource_attributes()["service.instance.id"]
    
    # Assert
    assert id1 != id2


def test_instance_id_consistent_for_same_instance():
    """
    Verify instance ID is consistent across multiple calls for same instance.
    """
    # Arrange
    stack = ObservabilityStack()
    
    # Act
    id1 = stack.get_resource_attributes()["service.instance.id"]
    id2 = stack.get_resource_attributes()["service.instance.id"]
    
    # Assert
    assert id1 == id2


# =============================================================================
# Default Values Tests
# =============================================================================

def test_default_service_name():
    """
    Verify default service name is 'bharatmarket-api'.
    """
    # Arrange
    stack = ObservabilityStack()
    
    # Act
    attrs = stack.get_resource_attributes()
    
    # Assert
    assert attrs["service.name"] == "bharatmarket-api"


def test_default_otlp_endpoint():
    """
    Verify default OTLP endpoint is 'http://localhost:4317'.
    """
    # Arrange
    stack = ObservabilityStack()
    
    # Assert
    assert stack.otlp_endpoint == "http://localhost:4317"


def test_default_cloud_provider():
    """
    Verify default cloud provider is 'gcp'.
    """
    # Arrange
    stack = ObservabilityStack()
    
    # Assert
    assert stack.cloud_provider == "gcp"


def test_default_cloud_region():
    """
    Verify default cloud region is 'asia-south1'.
    """
    # Arrange
    stack = ObservabilityStack()
    
    # Assert
    assert stack.cloud_region == "asia-south1"


def test_default_environment():
    """
    Verify default environment is 'production'.
    """
    # Arrange
    stack = ObservabilityStack()
    
    # Assert
    assert stack.environment == "production"


# =============================================================================
# Global Instance Test
# =============================================================================

def test_global_observability_instance():
    """
    Verify global observability instance exists (None by default).
    """
    # Assert - Global instance is None by default (initialized in main.py)
    assert observability is None


# =============================================================================
# FastAPI Instrumentation Tests
# =============================================================================

def test_fastapi_instrumentation_not_available():
    """Test FastAPI instrumentation when opentelemetry.instrumentation.fastapi is not installed (lines 21-23)."""
    with patch('backend.services.observability._FASTAPI_INSTRUMENTATION_AVAILABLE', False):
        with patch('backend.services.observability.FastAPIInstrumentor', None):
            stack = ObservabilityStack()
            # Should not raise error
            app = MagicMock()
            stack.instrument_fastapi(app)  # Should do nothing


@patch('backend.services.observability.FastAPIInstrumentor')
@patch('backend.services.observability.trace')
@patch('backend.services.observability.metrics')
def test_fastapi_instrumentation_success(mock_metrics, mock_trace, mock_instrumentor):
    """Test FastAPI instrumentation when available (lines 110-112)."""
    with patch('backend.services.observability._FASTAPI_INSTRUMENTATION_AVAILABLE', True):
        stack = ObservabilityStack()
        stack.initialize()  # Initialize first
        
        app = MagicMock()
        stack.instrument_fastapi(app)
        
        mock_instrumentor.instrument_app.assert_called_once_with(app)


# =============================================================================
# Shutdown Tests
# =============================================================================

@patch('backend.services.observability.trace')
@patch('backend.services.observability.metrics')
def test_shutdown_initialized(mock_metrics, mock_trace):
    """Test shutdown when providers are initialized (lines 116-120)."""
    stack = ObservabilityStack()
    stack.initialize()
    
    # Mock the providers
    mock_tracer = MagicMock()
    mock_meter = MagicMock()
    stack._tracer_provider = mock_tracer
    stack._meter_provider = mock_meter
    
    stack.shutdown()
    
    mock_tracer.shutdown.assert_called_once()
    mock_meter.shutdown.assert_called_once()


def test_shutdown_not_initialized():
    """Test shutdown when providers are not initialized."""
    stack = ObservabilityStack()
    
    # Should not raise error even if not initialized
    stack.shutdown()

def test_resource_attributes_completeness():
    """
    Verify all required OTel v1.38 resource attributes are present.
    """
    # Arrange
    stack = ObservabilityStack()
    required_attrs = [
        "service.name",
        "service.version",
        "deployment.environment",
        "cloud.provider",
        "cloud.region",
        "service.instance.id",
        "host.name",
    ]
    
    # Act
    attrs = stack.get_resource_attributes()
    
    # Assert
    for attr in required_attrs:
        assert attr in attrs, f"Missing required attribute: {attr}"

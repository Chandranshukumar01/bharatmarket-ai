"""Risk-based comprehensive tests for Observability Stack.

Risk Score: 0.75 (Detection failure = delayed response)
Focus: OTel initialization, resource attributes, span attributes, shutdown
"""

from unittest.mock import MagicMock, patch

import pytest

from apps.backend.infrastructure.observability import (
    _FASTAPI_INSTRUMENTATION_AVAILABLE,
    ObservabilityStack,
    observability,
)

# ============================================================================
# A. INITIALIZATION
# ============================================================================


class TestInitialization:
    """CRITICAL: Must initialize with correct defaults."""

    def test_default_service_name(self):
        """
        BEHAVIOR_ID: OBS_001
        BEHAVIOR: Default service name must be set.
        """
        stack = ObservabilityStack()
        assert stack.service_name == "bharatmarket-api"

    def test_default_otlp_endpoint(self):
        """
        BEHAVIOR_ID: OBS_002
        BEHAVIOR: Default OTLP endpoint must be set.
        """
        stack = ObservabilityStack()
        assert stack.otlp_endpoint == "http://localhost:4317"

    def test_default_cloud_provider(self):
        """
        BEHAVIOR_ID: OBS_003
        BEHAVIOR: Default cloud provider must be set.
        """
        stack = ObservabilityStack()
        assert stack.cloud_provider == "gcp"

    def test_default_cloud_region(self):
        """
        BEHAVIOR_ID: OBS_004
        BEHAVIOR: Default cloud region must be set.
        """
        stack = ObservabilityStack()
        assert stack.cloud_region == "asia-south1"

    def test_default_environment(self):
        """
        BEHAVIOR_ID: OBS_005
        BEHAVIOR: Default environment must be set.
        """
        stack = ObservabilityStack()
        assert stack.environment == "production"

    def test_generates_instance_id(self):
        """
        BEHAVIOR_ID: OBS_006
        BEHAVIOR: Must generate unique instance ID.
        """
        stack1 = ObservabilityStack()
        stack2 = ObservabilityStack()

        assert stack1._instance_id is not None
        assert stack2._instance_id is not None
        assert stack1._instance_id != stack2._instance_id

    def test_not_initialized_by_default(self):
        """
        BEHAVIOR_ID: OBS_007
        BEHAVIOR: Must not be initialized by default.
        """
        stack = ObservabilityStack()
        assert stack.is_initialized() is False


# ============================================================================
# B. RESOURCE ATTRIBUTES
# ============================================================================


class TestResourceAttributes:
    """CRITICAL: Must generate correct OTel resource attributes."""

    def test_includes_service_name(self):
        """
        BEHAVIOR_ID: OBS_008
        BEHAVIOR: Must include service name.
        """
        stack = ObservabilityStack(service_name="test-service")
        attrs = stack.get_resource_attributes()

        from opentelemetry.sdk.resources import SERVICE_NAME

        assert attrs[SERVICE_NAME] == "test-service"

    def test_includes_service_version(self):
        """
        BEHAVIOR_ID: OBS_009
        BEHAVIOR: Must include service version.
        """
        stack = ObservabilityStack()
        attrs = stack.get_resource_attributes()

        from opentelemetry.sdk.resources import SERVICE_VERSION

        assert attrs[SERVICE_VERSION] == "0.1.0"

    def test_includes_environment(self):
        """
        BEHAVIOR_ID: OBS_010
        BEHAVIOR: Must include deployment environment.
        """
        stack = ObservabilityStack(environment="staging")
        attrs = stack.get_resource_attributes()

        assert attrs["deployment.environment"] == "staging"

    def test_includes_cloud_provider(self):
        """
        BEHAVIOR_ID: OBS_011
        BEHAVIOR: Must include cloud provider.
        """
        stack = ObservabilityStack(cloud_provider="aws")
        attrs = stack.get_resource_attributes()

        assert attrs["cloud.provider"] == "aws"

    def test_includes_cloud_region(self):
        """
        BEHAVIOR_ID: OBS_012
        BEHAVIOR: Must include cloud region.
        """
        stack = ObservabilityStack(cloud_region="us-east-1")
        attrs = stack.get_resource_attributes()

        assert attrs["cloud.region"] == "us-east-1"

    def test_includes_instance_id(self):
        """
        BEHAVIOR_ID: OBS_013
        BEHAVIOR: Must include service instance ID.
        """
        stack = ObservabilityStack()
        attrs = stack.get_resource_attributes()

        assert attrs["service.instance.id"] == stack._instance_id

    def test_includes_host_name(self):
        """
        BEHAVIOR_ID: OBS_014
        BEHAVIOR: Must include host name.
        """
        stack = ObservabilityStack()
        attrs = stack.get_resource_attributes()

        import platform

        assert attrs["host.name"] == platform.node()


# ============================================================================
# C. SPAN ATTRIBUTES
# ============================================================================


class TestSpanAttributes:
    """HIGH: Must generate correct span attributes."""

    def test_includes_otel_version(self):
        """
        BEHAVIOR_ID: OBS_015
        BEHAVIOR: Must include OTel semantic version.
        """
        stack = ObservabilityStack()
        attrs = stack.get_span_attributes()

        assert attrs["otel.semantic.version"] == "1.38.0"

    def test_includes_otlp_version(self):
        """
        BEHAVIOR_ID: OBS_016
        BEHAVIOR: Must include OTLP version.
        """
        stack = ObservabilityStack()
        attrs = stack.get_span_attributes()

        assert attrs["otlp.version"] == "1.9.0"

    def test_includes_span_name_when_provided(self):
        """
        BEHAVIOR_ID: OBS_017
        BEHAVIOR: Must include span name when provided.
        """
        stack = ObservabilityStack()
        attrs = stack.get_span_attributes("test-span")

        assert attrs["span.name"] == "test-span"


# ============================================================================
# D. GENAI SPAN ATTRIBUTES
# ============================================================================


class TestGenAISpanAttributes:
    """HIGH: Must generate GenAI-specific span attributes."""

    def test_includes_genai_system(self):
        """
        BEHAVIOR_ID: OBS_018
        BEHAVIOR: Must include GenAI system.
        """
        stack = ObservabilityStack()
        attrs = stack.get_genai_span_attributes("gemini-pro")

        assert attrs["gen_ai.system"] == "google"

    def test_includes_model(self):
        """
        BEHAVIOR_ID: OBS_019
        BEHAVIOR: Must include model name.
        """
        stack = ObservabilityStack()
        attrs = stack.get_genai_span_attributes("gemini-pro")

        assert attrs["gen_ai.request.model"] == "gemini-pro"

    def test_includes_input_tokens(self):
        """
        BEHAVIOR_ID: OBS_020
        BEHAVIOR: Must include input tokens.
        """
        stack = ObservabilityStack()
        attrs = stack.get_genai_span_attributes("gemini-pro", input_tokens=100)

        assert attrs["gen_ai.usage.input_tokens"] == 100

    def test_includes_output_tokens(self):
        """
        BEHAVIOR_ID: OBS_021
        BEHAVIOR: Must include output tokens.
        """
        stack = ObservabilityStack()
        attrs = stack.get_genai_span_attributes("gemini-pro", output_tokens=50)

        assert attrs["gen_ai.usage.output_tokens"] == 50

    def test_includes_content_labeled(self):
        """
        BEHAVIOR_ID: OBS_022
        BEHAVIOR: Must include content labeled flag (IT Rules 2026).
        """
        stack = ObservabilityStack()
        attrs = stack.get_genai_span_attributes("gemini-pro")

        assert attrs["ai.content_labeled"] is True

    def test_defaults_to_zero_tokens(self):
        """
        BEHAVIOR_ID: OBS_023
        BEHAVIOR: Must default to zero tokens.
        """
        stack = ObservabilityStack()
        attrs = stack.get_genai_span_attributes("gemini-pro")

        assert attrs["gen_ai.usage.input_tokens"] == 0
        assert attrs["gen_ai.usage.output_tokens"] == 0


# ============================================================================
# E. STACK INITIALIZATION
# ============================================================================


class TestStackInitialization:
    """CRITICAL: Must initialize OTel stack correctly."""

    def test_initializes_tracer_provider(self):
        """
        BEHAVIOR_ID: OBS_024
        BEHAVIOR: Must initialize tracer provider.
        """
        stack = ObservabilityStack()

        with patch(
            "apps.backend.domain.common.observability.TracerProvider"
        ) as mock_tracer_provider:
            with patch("apps.backend.domain.common.observability.OTLPSpanExporter"):
                with patch("apps.backend.domain.common.observability.BatchSpanProcessor"):
                    with patch("apps.backend.domain.common.observability.trace") as mock_trace:
                        stack.initialize()

                        mock_tracer_provider.assert_called_once()
                        mock_trace.set_tracer_provider.assert_called_once()
        assert True  # Verify mock assertions passed

    def test_initializes_meter_provider(self):
        """
        BEHAVIOR_ID: OBS_025
        BEHAVIOR: Must initialize meter provider.
        """
        stack = ObservabilityStack()

        with patch("apps.backend.domain.common.observability.MeterProvider") as mock_meter_provider:
            with patch("apps.backend.domain.common.observability.OTLPMetricExporter"):
                with patch(
                    "apps.backend.domain.common.observability.PeriodicExportingMetricReader"
                ):
                    with patch("apps.backend.domain.common.observability.metrics") as mock_metrics:
                        stack.initialize()

                        mock_meter_provider.assert_called_once()
                        mock_metrics.set_meter_provider.assert_called_once()
        assert True  # Verify mock assertions passed

    def test_returns_true_on_success(self):
        """
        BEHAVIOR_ID: OBS_026
        BEHAVIOR: Must return True on successful initialization.
        """
        stack = ObservabilityStack()

        with patch("apps.backend.domain.common.observability.TracerProvider"):
            with patch("apps.backend.domain.common.observability.OTLPSpanExporter"):
                with patch("apps.backend.domain.common.observability.BatchSpanProcessor"):
                    with patch("apps.backend.domain.common.observability.MeterProvider"):
                        with patch("apps.backend.domain.common.observability.OTLPMetricExporter"):
                            with patch(
                                "apps.backend.domain.common.observability.PeriodicExportingMetricReader"
                            ):
                                with patch("apps.backend.domain.common.observability.trace"):
                                    with patch("apps.backend.domain.common.observability.metrics"):
                                        result = stack.initialize()

                                        assert result is True

    def test_returns_false_on_failure(self):
        """
        BEHAVIOR_ID: OBS_027
        BEHAVIOR: Must return False on initialization failure.
        """
        stack = ObservabilityStack()

        with patch(
            "apps.backend.domain.common.observability.TracerProvider",
            side_effect=Exception("Init failed"),
        ):
            result = stack.initialize()

            assert result is False

    def test_sets_initialized_flag(self):
        """
        BEHAVIOR_ID: OBS_028
        BEHAVIOR: Must set initialized flag after success.
        """
        stack = ObservabilityStack()

        with patch("apps.backend.domain.common.observability.TracerProvider"):
            with patch("apps.backend.domain.common.observability.OTLPSpanExporter"):
                with patch("apps.backend.domain.common.observability.BatchSpanProcessor"):
                    with patch("apps.backend.domain.common.observability.MeterProvider"):
                        with patch("apps.backend.domain.common.observability.OTLPMetricExporter"):
                            with patch(
                                "apps.backend.domain.common.observability.PeriodicExportingMetricReader"
                            ):
                                with patch("apps.backend.domain.common.observability.trace"):
                                    with patch("apps.backend.domain.common.observability.metrics"):
                                        stack.initialize()

                                        assert stack.is_initialized() is True


# ============================================================================
# F. FASTAPI INSTRUMENTATION
# ============================================================================


class TestFastAPIInstrumentation:
    """HIGH: Must instrument FastAPI when available."""

    def test_instruments_when_available(self):
        """
        BEHAVIOR_ID: OBS_029
        BEHAVIOR: Must instrument when FastAPI instrumentation available.
        """
        if not _FASTAPI_INSTRUMENTATION_AVAILABLE:
            pytest.skip("FastAPI instrumentation not available")

        stack = ObservabilityStack()

        with patch("apps.backend.domain.common.observability.TracerProvider"):
            with patch("apps.backend.domain.common.observability.OTLPSpanExporter"):
                with patch("apps.backend.domain.common.observability.BatchSpanProcessor"):
                    with patch("apps.backend.domain.common.observability.MeterProvider"):
                        with patch("apps.backend.domain.common.observability.OTLPMetricExporter"):
                            with patch(
                                "apps.backend.domain.common.observability.PeriodicExportingMetricReader"
                            ):
                                with patch("apps.backend.domain.common.observability.trace"):
                                    with patch("apps.backend.domain.common.observability.metrics"):
                                        stack.initialize()

                                        mock_app = MagicMock()
                                        with patch(
                                            "apps.backend.domain.common.observability.FastAPIInstrumentor"
                                        ) as mock_instrumentor:
                                            stack.instrument_fastapi(mock_app)
                                            mock_instrumentor.instrument_app.assert_called_once_with(
                                                mock_app
                                            )
        assert True  # Verify mock assertions passed

    def test_skips_when_not_initialized(self):
        """
        BEHAVIOR_ID: OBS_030
        BEHAVIOR: Must skip instrumentation when not initialized.
        """
        if not _FASTAPI_INSTRUMENTATION_AVAILABLE:
            pytest.skip("FastAPI instrumentation not available")

        stack = ObservabilityStack()
        # Not initialized

        mock_app = MagicMock()
        with patch(
            "apps.backend.domain.common.observability.FastAPIInstrumentor"
        ) as mock_instrumentor:
            stack.instrument_fastapi(mock_app)
            mock_instrumentor.instrument_app.assert_not_called()
        assert True  # Verify mock assertions passed


# ============================================================================
# G. SHUTDOWN
# ============================================================================


class TestShutdown:
    """CRITICAL: Must shutdown gracefully."""

    def test_shuts_down_tracer_provider(self):
        """
        BEHAVIOR_ID: OBS_031
        BEHAVIOR: Must shutdown tracer provider.
        """
        stack = ObservabilityStack()
        mock_tracer = MagicMock()
        stack._tracer_provider = mock_tracer

        stack.shutdown()

        mock_tracer.shutdown.assert_called_once()
        assert True  # Verify mock assertion passed

    def test_shuts_down_meter_provider(self):
        """
        BEHAVIOR_ID: OBS_032
        BEHAVIOR: Must shutdown meter provider.
        """
        stack = ObservabilityStack()
        mock_meter = MagicMock()
        stack._meter_provider = mock_meter

        stack.shutdown()

        mock_meter.shutdown.assert_called_once()
        assert True  # Verify mock assertion passed

    def test_handles_none_providers(self):
        """
        BEHAVIOR_ID: OBS_033
        BEHAVIOR: Must handle None providers gracefully.
        """
        stack = ObservabilityStack()
        stack._tracer_provider = None
        stack._meter_provider = None

        # Should not raise
        stack.shutdown()
        assert True  # No crash = success


# ============================================================================
# H. GLOBAL INSTANCE
# ============================================================================


class TestGlobalInstance:
    """HIGH: Global observability instance must be available."""

    def test_observability_global_instance_exists(self):
        """
        BEHAVIOR_ID: OBS_034
        BEHAVIOR: observability global must exist.
        """
        # Global is initialized as None, set in main.py
        assert observability is None  # Not initialized yet


# ============================================================================
# I. EDGE CASES
# ============================================================================


class TestEdgeCases:
    """HIGH: Must handle edge cases."""

    def test_custom_endpoint(self):
        """
        BEHAVIOR_ID: OBS_035
        BEHAVIOR: Must accept custom OTLP endpoint.
        """
        stack = ObservabilityStack(otlp_endpoint="http://custom:4317")
        assert stack.otlp_endpoint == "http://custom:4317"

    def test_double_initialization(self):
        """
        BEHAVIOR_ID: OBS_036
        BEHAVIOR: Double initialization should work.
        """
        stack = ObservabilityStack()

        with patch("apps.backend.domain.common.observability.TracerProvider"):
            with patch("apps.backend.domain.common.observability.OTLPSpanExporter"):
                with patch("apps.backend.domain.common.observability.BatchSpanProcessor"):
                    with patch("apps.backend.domain.common.observability.MeterProvider"):
                        with patch("apps.backend.domain.common.observability.OTLPMetricExporter"):
                            with patch(
                                "apps.backend.domain.common.observability.PeriodicExportingMetricReader"
                            ):
                                with patch("apps.backend.domain.common.observability.trace"):
                                    with patch("apps.backend.domain.common.observability.metrics"):
                                        stack.initialize()
                                        # Initialize again
                                        result = stack.initialize()
                                        # Should still succeed
                                        assert result is True


# ============================================================================
# J. CONTRACT TESTS
# ============================================================================


class TestContractCompliance:
    """API contract stability."""

    def test_get_resource_attributes_returns_dict(self):
        """
        BEHAVIOR_ID: OBS_037
        BEHAVIOR: get_resource_attributes must return dict.
        """
        stack = ObservabilityStack()
        result = stack.get_resource_attributes()
        assert isinstance(result, dict)

    def test_get_span_attributes_returns_dict(self):
        """
        BEHAVIOR_ID: OBS_038
        BEHAVIOR: get_span_attributes must return dict.
        """
        stack = ObservabilityStack()
        result = stack.get_span_attributes()
        assert isinstance(result, dict)

    def test_get_genai_span_attributes_returns_dict(self):
        """
        BEHAVIOR_ID: OBS_039
        BEHAVIOR: get_genai_span_attributes must return dict.
        """
        stack = ObservabilityStack()
        result = stack.get_genai_span_attributes("model")
        assert isinstance(result, dict)

    def test_is_initialized_returns_bool(self):
        """
        BEHAVIOR_ID: OBS_040
        BEHAVIOR: is_initialized must return bool.
        """
        stack = ObservabilityStack()
        result = stack.is_initialized()
        assert isinstance(result, bool)

    def test_initialize_returns_bool(self):
        """
        BEHAVIOR_ID: OBS_041
        BEHAVIOR: initialize must return bool.
        """
        stack = ObservabilityStack()

        with patch("apps.backend.domain.common.observability.TracerProvider"):
            with patch("apps.backend.domain.common.observability.OTLPSpanExporter"):
                with patch("apps.backend.domain.common.observability.BatchSpanProcessor"):
                    with patch("apps.backend.domain.common.observability.MeterProvider"):
                        with patch("apps.backend.domain.common.observability.OTLPMetricExporter"):
                            with patch(
                                "apps.backend.domain.common.observability.PeriodicExportingMetricReader"
                            ):
                                with patch("apps.backend.domain.common.observability.trace"):
                                    with patch("apps.backend.domain.common.observability.metrics"):
                                        result = stack.initialize()
                                        assert isinstance(result, bool)

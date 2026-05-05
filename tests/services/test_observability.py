import pytest
from unittest.mock import patch, MagicMock

from apps.backend.services.observability import ObservabilityStack

def test_observability_initialization_success():
    """Test successful initialization of OpenTelemetry stack."""
    # Mock all OpenTelemetry components
    with patch("backend.services.observability.OTLPSpanExporter"), \
         patch("backend.services.observability.BatchSpanProcessor"), \
         patch("backend.services.observability.TracerProvider") as mock_tp, \
         patch("backend.services.observability.trace.set_tracer_provider"), \
         patch("backend.services.observability.OTLPMetricExporter"), \
         patch("backend.services.observability.PeriodicExportingMetricReader"), \
         patch("backend.services.observability.MeterProvider") as mock_mp, \
         patch("backend.services.observability.metrics.set_meter_provider"):
        
        stack = ObservabilityStack()
        success = stack.initialize()
        
        assert success is True
        assert stack._tracer_provider is not None
        assert stack._meter_provider is not None
        mock_tp.assert_called_once()
        mock_mp.assert_called_once()

def test_observability_initialization_failure():
    """Test initialization failure when a component raises an exception."""
    with patch("backend.services.observability.OTLPSpanExporter", side_effect=Exception("Exporter failed")):
        stack = ObservabilityStack()
        success = stack.initialize()
        
        assert success is False
        assert stack._tracer_provider is None

def test_instrument_fastapi():
    """Test FastAPI instrumentation calls."""
    with patch("backend.services.observability.FastAPIInstrumentor.instrument_app") as mock_instrument:
        stack = ObservabilityStack()
        app = MagicMock()
        
        # Test before initialization (should not instrument)
        stack.instrument_fastapi(app)
        mock_instrument.assert_not_called()
        
        # Manually set tracer provider (bypass init for tests)
        stack._tracer_provider = MagicMock()
        stack.instrument_fastapi(app)
        mock_instrument.assert_called_once_with(app)

def test_observability_shutdown():
    """Test shutdown of providers."""
    stack = ObservabilityStack()
    mock_tp = MagicMock()
    mock_mp = MagicMock()
    stack._tracer_provider = mock_tp
    stack._meter_provider = mock_mp
    
    stack.shutdown()
    
    mock_tp.shutdown.assert_called_once()
    mock_mp.shutdown.assert_called_once()

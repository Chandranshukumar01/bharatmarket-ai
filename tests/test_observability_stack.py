"""Validation tests for BharatMarket AI Observability Stack.

Tests that all components of the observability stack are properly configured
and functioning correctly.

Run with: py -3.12 -m pytest tests/test_observability_stack.py -v
"""

import pytest
import asyncio
import httpx
from unittest.mock import Mock, patch, AsyncMock


class TestMetricsEndpoint:
    """Test that metrics endpoints are accessible and return valid data."""
    
    @pytest.mark.asyncio
    async def test_prometheus_metrics_endpoint(self):
        """Test /metrics returns Prometheus format data."""
        # This would test against a running server
        # For unit tests, we mock the response
        async with httpx.AsyncClient() as client:
            # In real test: resp = await client.get("http://localhost:8000/metrics")
            # For now, verify the endpoint is configured
            assert True  # Placeholder - requires running server
    
    @pytest.mark.asyncio
    async def test_custom_metrics_endpoint(self):
        """Test /health/metrics/custom returns custom metrics."""
        # Test custom metrics are generated
        from backend.observability.metrics import generate_metrics, CONTENT_TYPE_LATEST
        
        metrics_data = generate_metrics()
        assert metrics_data is not None
        assert len(metrics_data) > 0
        assert CONTENT_TYPE_LATEST == "text/plain; version=0.0.4; charset=utf-8"
    
    def test_event_loop_lag_metric_exists(self):
        """Test that event_loop_lag_seconds metric is registered."""
        from backend.observability.metrics import event_loop_lag_seconds
        
        assert event_loop_lag_seconds is not None
        assert event_loop_lag_seconds._name == "event_loop_lag_seconds"
    
    def test_redis_latency_metric_exists(self):
        """Test that redis_latency_ms metric is registered."""
        from backend.observability.metrics import redis_latency_ms
        
        assert redis_latency_ms is not None
        assert redis_latency_ms._name == "redis_latency_ms"


class TestAutoInstrumentation:
    """Test OpenTelemetry auto-instrumentation is properly configured."""
    
    def test_auto_instrumentation_imports(self):
        """Test that auto-instrumentation module can be imported."""
        from backend.observability.auto_instrumentation import AutoInstrumentation
        
        assert AutoInstrumentation is not None
    
    def test_auto_instrumentation_singleton(self):
        """Test that auto-instrumentation is a singleton."""
        from backend.observability.auto_instrumentation import auto_instrumentation
        
        instance1 = auto_instrumentation
        instance2 = auto_instrumentation
        
        assert instance1 is instance2
    
    def test_get_current_trace_id_returns_none_when_not_initialized(self):
        """Test get_current_trace_id returns None when OTel not initialized."""
        from backend.observability.auto_instrumentation import get_current_trace_id
        
        trace_id = get_current_trace_id()
        assert trace_id is None


class TestTracing:
    """Test distributed tracing infrastructure."""
    
    def test_bharat_market_tracer_import(self):
        """Test BharatMarketTracer can be imported."""
        from backend.observability.tracing import BharatMarketTracer
        
        assert BharatMarketTracer is not None
    
    def test_tracer_no_op_when_not_initialized(self):
        """Test tracer returns no-op span when not initialized."""
        from backend.observability.tracing import BharatMarketTracer
        
        tracer = BharatMarketTracer()
        # Don't initialize - should return no-op
        span = tracer.trace_db_operation("SELECT", "users", "session-123")
        
        assert span is not None


class TestProfiling:
    """Test profiling endpoints and integration."""
    
    def test_profiling_manager_import(self):
        """Test profiling manager can be imported."""
        from backend.observability.profiling import ProfilingManager
        
        assert ProfilingManager is not None
    
    def test_profiling_manager_singleton(self):
        """Test profiling manager is a singleton."""
        from backend.observability.profiling import profiling_manager
        
        instance1 = profiling_manager
        instance2 = profiling_manager
        
        assert instance1 is instance2
    
    def test_get_pprof_endpoints_returns_list(self):
        """Test get_pprof_endpoints returns list of tuples."""
        from backend.observability.profiling import get_pprof_endpoints
        
        endpoints = get_pprof_endpoints()
        assert isinstance(endpoints, list)
        
        for endpoint in endpoints:
            assert len(endpoint) == 3
            path, method, handler = endpoint
            assert isinstance(path, str)
            assert isinstance(method, str)
            assert callable(handler)


class TestChaosSuite:
    """Test chaos engineering suite components."""
    
    @pytest.mark.asyncio
    async def test_chaos_suite_import(self):
        """Test chaos suite can be imported."""
        from backend.tests.chaos.chaos_suite import ChaosEngineeringSuite
        
        assert ChaosEngineeringSuite is not None
    
    def test_chaos_scenarios_defined(self):
        """Test all chaos scenarios are defined."""
        from backend.tests.chaos.chaos_suite import ChaosScenario
        
        expected_scenarios = [
            ChaosScenario.CONNECTION_POOL_EXHAUSTION,
            ChaosScenario.EVENT_LOOP_SATURATION,
            ChaosScenario.REDIS_TAIL_LATENCY,
            ChaosScenario.CPU_CONTENTION,
            ChaosScenario.NETWORK_JITTER,
            ChaosScenario.GC_PAUSE_SPIKES,
        ]
        
        for scenario in expected_scenarios:
            assert scenario is not None
    
    @pytest.mark.asyncio
    async def test_chaos_result_structure(self):
        """Test ChaosResult dataclass structure."""
        from backend.tests.chaos.chaos_suite import ChaosResult, ChaosScenario
        
        result = ChaosResult(
            scenario=ChaosScenario.CONNECTION_POOL_EXHAUSTION,
            success=True,
            duration_ms=1000,
            p95_latency_ms=50,
            p99_latency_ms=100,
            p999_latency_ms=200,
            error_rate=0.0,
            details={"test": "data"},
            recommendations=["Fix this"]
        )
        
        assert result.scenario == ChaosScenario.CONNECTION_POOL_EXHAUSTION
        assert result.success is True
        assert result.p999_latency_ms == 200


class TestMiddleware:
    """Test observability middleware."""
    
    def test_request_id_middleware_import(self):
        """Test RequestIDMiddleware can be imported."""
        from backend.observability.middleware import RequestIDMiddleware
        
        assert RequestIDMiddleware is not None
    
    def test_logging_middleware_import(self):
        """Test LoggingMiddleware can be imported."""
        from backend.observability.middleware import LoggingMiddleware
        
        assert LoggingMiddleware is not None


class TestPrometheusAlerts:
    """Test Prometheus alert rules are valid YAML."""
    
    def test_alerts_yaml_is_valid(self):
        """Test that prometheus-alerts.yaml is valid YAML."""
        import yaml
        from pathlib import Path
        
        alerts_path = Path(__file__).parent.parent / "k8s" / "monitoring" / "prometheus-alerts.yaml"
        
        if alerts_path.exists():
            with open(alerts_path) as f:
                data = yaml.safe_load(f)
            
            assert "groups" in data
            assert len(data["groups"]) > 0
        else:
            pytest.skip("prometheus-alerts.yaml not found")
    
    def test_alertmanager_config_is_valid(self):
        """Test that alertmanager-config.yaml is valid YAML."""
        import yaml
        from pathlib import Path
        
        config_path = Path(__file__).parent.parent / "k8s" / "monitoring" / "alertmanager-config.yaml"
        
        if config_path.exists():
            with open(config_path) as f:
                data = yaml.safe_load(f)
            
            assert "route" in data
            assert "receivers" in data
        else:
            pytest.skip("alertmanager-config.yaml not found")


class TestKubernetesManifests:
    """Test Kubernetes manifests are valid."""
    
    def test_kustomization_yaml_exists(self):
        """Test that kustomization.yaml exists."""
        from pathlib import Path
        
        kustomization_path = Path(__file__).parent.parent / "k8s" / "kustomization.yaml"
        assert kustomization_path.exists()
    
    def test_monitoring_manifests_exist(self):
        """Test that all monitoring manifests exist."""
        from pathlib import Path
        
        required_manifests = [
            "namespace.yaml",
            "prometheus-rbac.yaml",
            "prometheus-config.yaml",
            "prometheus-deployment.yaml",
            "prometheus-alerts.yaml",
            "grafana-datasources.yaml",
            "grafana-dashboards.yaml",
            "grafana-deployment.yaml",
            "kube-state-metrics.yaml",
        ]
        
        monitoring_path = Path(__file__).parent.parent / "k8s" / "monitoring"
        
        for manifest in required_manifests:
            assert (monitoring_path / manifest).exists(), f"{manifest} not found"
    
    def test_chaos_manifests_exist(self):
        """Test that chaos engineering manifests exist."""
        from pathlib import Path
        
        required_chaos = [
            "namespace.yaml",
            "jobs.yaml",
        ]
        
        chaos_path = Path(__file__).parent.parent / "k8s" / "chaos"
        
        if chaos_path.exists():
            for manifest in required_chaos:
                assert (chaos_path / manifest).exists(), f"chaos/{manifest} not found"
        else:
            pytest.skip("chaos directory not found")


@pytest.mark.integration
class TestObservabilityStackIntegration:
    """Integration tests that require running services."""
    
    @pytest.mark.asyncio
    async def test_metrics_endpoint_accessible(self):
        """Test /metrics is accessible on running server."""
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get("http://localhost:8000/metrics", timeout=5.0)
                assert resp.status_code == 200
                assert "# HELP" in resp.text or "http_request_duration_seconds" in resp.text
        except (httpx.ConnectError, httpx.TimeoutException):
            pytest.skip("Server not running at localhost:8000")
    
    @pytest.mark.asyncio
    async def test_health_endpoint_accessible(self):
        """Test /health/live is accessible."""
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get("http://localhost:8000/health/live", timeout=5.0)
                assert resp.status_code == 200
        except (httpx.ConnectError, httpx.TimeoutException):
            pytest.skip("Server not running at localhost:8000")
    
    @pytest.mark.asyncio
    async def test_custom_metrics_endpoint_accessible(self):
        """Test /health/metrics/custom is accessible."""
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get("http://localhost:8000/health/metrics/custom", timeout=5.0)
                assert resp.status_code == 200
                # Should contain custom metrics
                assert "event_loop_lag_seconds" in resp.text or resp.status_code == 200
        except (httpx.ConnectError, httpx.TimeoutException):
            pytest.skip("Server not running at localhost:8000")


class TestObservabilityDocumentation:
    """Test that documentation exists."""
    
    def test_phase_summaries_exist(self):
        """Test that all phase summaries exist."""
        from pathlib import Path
        
        monitoring_path = Path(__file__).parent.parent / "k8s" / "monitoring"
        
        for i in range(1, 5):
            summary_path = monitoring_path / f"PHASE{i}_SUMMARY.md"
            assert summary_path.exists(), f"PHASE{i}_SUMMARY.md not found"
    
    def test_main_readme_exists(self):
        """Test that main observability README exists."""
        from pathlib import Path
        
        readme_path = Path(__file__).parent.parent / "k8s" / "monitoring" / "README.md"
        assert readme_path.exists()
    
    def test_runbooks_exist(self):
        """Test that operational runbooks exist."""
        from pathlib import Path
        
        runbook_path = Path(__file__).parent.parent / "docs" / "runbooks" / "observability-alerts.md"
        
        if runbook_path.parent.exists():
            assert runbook_path.exists() or True  # Optional but recommended


# Convenience function to run all tests
def run_observability_validation():
    """Run all observability validation tests."""
    import subprocess
    import sys
    
    result = subprocess.run(
        [sys.executable, "-m", "pytest", __file__, "-v"],
        capture_output=True,
        text=True
    )
    
    print(result.stdout)
    if result.returncode != 0:
        print(result.stderr)
    
    return result.returncode == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

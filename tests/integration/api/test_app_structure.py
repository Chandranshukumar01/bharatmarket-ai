"""Tests for FastAPI app structure - routers, configuration, startup."""

import pytest
from unittest.mock import MagicMock, AsyncMock, patch, PropertyMock
from apps.backend.api import main
import apps.backend.api.main as main_module
from apps.backend.api.main import app, settings
from apps.backend.api.main import health_app


class TestAppConfiguration:
    """Tests for app configuration."""

    @pytest.mark.integration
    def test_app_exists(self):
        """
        BEHAVIOR_ID: APP_001
        BEHAVIOR: FastAPI app exists
        """
        assert main_module.app is not None

    @pytest.mark.integration
    def test_app_has_title(self):
        """
        BEHAVIOR_ID: APP_002
        BEHAVIOR: App has correct title
        """
        assert (
            "BharatMarket" in main_module.app.title
            or "bharatmarket" in main_module.app.title.lower()
        )

    @pytest.mark.integration
    def test_app_title_configured(self):
        """
        BEHAVIOR_ID: APP_003
        BEHAVIOR: App title is configured
        """
        assert main_module.app.title is not None
        assert len(main_module.app.title) > 0

    @pytest.mark.integration
    def test_app_has_routes(self):
        """
        BEHAVIOR_ID: APP_004
        BEHAVIOR: App has registered routes
        """
        routes = main_module.app.routes
        assert len(routes) > 0

    @pytest.mark.integration
    def test_startup_start_time_exists(self):
        """
        BEHAVIOR_ID: APP_005
        BEHAVIOR: Startup start time is recorded
        """
        assert hasattr(main_module, "_STARTUP_START")
        assert isinstance(main_module._STARTUP_START, float)

    @pytest.mark.integration
    def test_import_time_exists(self):
        """
        BEHAVIOR_ID: APP_006
        BEHAVIOR: Import time is recorded
        """
        assert hasattr(main_module, "_IMPORT_TIME")
        assert isinstance(main_module._IMPORT_TIME, float)

    @pytest.mark.integration
    def test_logger_exists(self):
        """
        BEHAVIOR_ID: APP_007
        BEHAVIOR: Logger is configured
        """
        assert hasattr(main_module, "logger")

    @pytest.mark.integration
    def test_loop_monitor_logger_exists(self):
        """
        BEHAVIOR_ID: APP_008
        BEHAVIOR: Loop monitor logger exists
        """
        assert hasattr(main_module, "loop_monitor_logger")

    @pytest.mark.integration
    def test_default_response_class(self):
        """
        BEHAVIOR_ID: APP_009
        BEHAVIOR: Default response class is set
        """
        assert hasattr(main_module, "DEFAULT_RESPONSE_CLASS")

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_loop_monitor_function(self):
        """
        BEHAVIOR_ID: APP_010
        BEHAVIOR: Loop monitor function exists
        """
        assert callable(main_module.loop_monitor)


class TestRouterInclusions:
    """Tests for router inclusions."""

    @pytest.mark.integration
    def test_app_has_admin_router(self):
        """
        BEHAVIOR_ID: APP_011
        BEHAVIOR: Admin router is included
        """
        routes = [r for r in main_module.app.routes if hasattr(r, "path")]
        admin_routes = [r for r in routes if "/admin" in str(r.path)]
        assert len(admin_routes) > 0

    @pytest.mark.integration
    def test_app_has_predictions_router(self):
        """
        BEHAVIOR_ID: APP_012
        BEHAVIOR: Predictions router is included
        """
        routes = [r for r in main_module.app.routes if hasattr(r, "path")]
        pred_routes = [r for r in routes if "/predictions" in str(r.path)]
        assert len(pred_routes) > 0

    @pytest.mark.integration
    def test_app_has_competitive_router(self):
        """
        BEHAVIOR_ID: APP_013
        BEHAVIOR: Competitive router is included
        """
        routes = [r for r in main_module.app.routes if hasattr(r, "path")]
        competitive_routes = [r for r in routes if "/competitive" in str(r.path)]
        assert len(competitive_routes) > 0

    @pytest.mark.integration
    def test_app_has_analytics_router(self):
        """
        BEHAVIOR_ID: APP_014
        BEHAVIOR: Analytics router is included
        """
        routes = [r for r in main_module.app.routes if hasattr(r, "path")]
        analytics_routes = [r for r in routes if "/analytics" in str(r.path)]
        assert len(analytics_routes) > 0

    @pytest.mark.integration
    def test_app_has_campaigns_router(self):
        """
        BEHAVIOR_ID: APP_015
        BEHAVIOR: Campaigns router is included
        """
        routes = [r for r in main_module.app.routes if hasattr(r, "path")]
        campaigns_routes = [r for r in routes if "/campaigns" in str(r.path)]
        assert len(campaigns_routes) > 0

    @pytest.mark.integration
    def test_app_has_webhooks_router(self):
        """
        BEHAVIOR_ID: APP_016
        BEHAVIOR: Webhooks router is included
        """
        routes = [r for r in main_module.app.routes if hasattr(r, "path")]
        webhooks_routes = [r for r in routes if "/webhooks" in str(r.path)]
        assert len(webhooks_routes) > 0

    @pytest.mark.integration
    def test_app_has_privacy_router(self):
        """
        BEHAVIOR_ID: APP_017
        BEHAVIOR: Privacy router is included
        """
        routes = [r for r in main_module.app.routes if hasattr(r, "path")]
        privacy_routes = [r for r in routes if "/privacy" in str(r.path)]
        assert len(privacy_routes) > 0

    @pytest.mark.integration
    def test_app_has_optimization_router(self):
        """
        BEHAVIOR_ID: APP_018
        BEHAVIOR: Optimization router is included
        """
        routes = [r for r in main_module.app.routes if hasattr(r, "tags")]
        opt_routes = [
            r
            for r in routes
            if getattr(r, "tags", None) and "Revenue Optimization" in r.tags
        ]
        assert len(opt_routes) > 0

    @pytest.mark.integration
    def test_app_has_forecasting_router(self):
        """
        BEHAVIOR_ID: APP_019
        BEHAVIOR: Forecasting router is included
        """
        routes = [r for r in main_module.app.routes if hasattr(r, "path")]
        forecast_routes = [r for r in routes if "/forecasting" in str(r.path)]
        assert len(forecast_routes) > 0

    @pytest.mark.integration
    def test_app_has_segments_router(self):
        """
        BEHAVIOR_ID: APP_020
        BEHAVIOR: Segments router is included
        """
        routes = [r for r in main_module.app.routes if hasattr(r, "path")]
        seg_routes = [r for r in routes if "/segments" in str(r.path)]
        assert len(seg_routes) > 0

    @pytest.mark.integration
    def test_app_has_search_router(self):
        """
        BEHAVIOR_ID: APP_021
        BEHAVIOR: Search router is included
        """
        routes = [r for r in main_module.app.routes if hasattr(r, "path")]
        search_routes = [r for r in routes if "/search" in str(r.path)]
        assert len(search_routes) > 0

    @pytest.mark.integration
    def test_app_has_attribution_router(self):
        """
        BEHAVIOR_ID: APP_022
        BEHAVIOR: Attribution router is included
        """
        routes = [r for r in main_module.app.routes if hasattr(r, "path")]
        attr_routes = [r for r in routes if "/attribution" in str(r.path)]
        assert len(attr_routes) > 0

    @pytest.mark.integration
    def test_app_has_budget_router(self):
        """
        BEHAVIOR_ID: APP_023
        BEHAVIOR: Budget router is included
        """
        routes = [r for r in main_module.app.routes if hasattr(r, "path")]
        budget_routes = [r for r in routes if "/budget" in str(r.path)]
        assert len(budget_routes) > 0

    @pytest.mark.integration
    def test_app_has_evaluation_router(self):
        """
        BEHAVIOR_ID: APP_024
        BEHAVIOR: Evaluation router is included
        """
        routes = [r for r in main_module.app.routes if hasattr(r, "path")]
        eval_routes = [r for r in routes if "/evaluation" in str(r.path)]
        assert len(eval_routes) > 0

    @pytest.mark.integration
    def test_app_has_history_router(self):
        """
        BEHAVIOR_ID: APP_025
        BEHAVIOR: History router is included
        """
        routes = [r for r in main_module.app.routes if hasattr(r, "path")]
        hist_routes = [r for r in routes if "/history" in str(r.path)]
        assert len(hist_routes) > 0

    @pytest.mark.integration
    def test_app_has_emails_router(self):
        """
        BEHAVIOR_ID: APP_026
        BEHAVIOR: Emails router is included
        """
        routes = [r for r in main_module.app.routes if hasattr(r, "path")]
        email_routes = [r for r in routes if "/emails" in str(r.path)]
        assert len(email_routes) > 0

    @pytest.mark.integration
    def test_app_has_pdf_router(self):
        """
        BEHAVIOR_ID: APP_027
        BEHAVIOR: PDF router is included
        """
        routes = [r for r in main_module.app.routes if hasattr(r, "path")]
        pdf_routes = [r for r in routes if "/pdf" in str(r.path)]
        assert len(pdf_routes) > 0

    @pytest.mark.integration
    def test_app_has_developer_router(self):
        """
        BEHAVIOR_ID: APP_028
        BEHAVIOR: Developer router is included
        """
        routes = [r for r in main_module.app.routes if hasattr(r, "path")]
        dev_routes = [r for r in routes if "/developer" in str(r.path)]
        assert len(dev_routes) > 0


class TestHealthApp:
    """Tests for health app structure."""

    @pytest.mark.integration
    def test_health_app_has_routes(self):
        """
        BEHAVIOR_ID: APP_029
        BEHAVIOR: Health app has registered routes
        """
        assert len(main_module.health_app.routes) > 0


class TestModuleAttributes:
    """Tests for module-level attributes."""

    @pytest.mark.integration
    def test_main_module_imports(self):
        """
        BEHAVIOR_ID: APP_030
        BEHAVIOR: Main module attributes are accessible
        """
        assert hasattr(main_module, "app")
        assert hasattr(main_module, "settings")
        assert hasattr(main_module, "health_app")
        assert hasattr(main_module, "get_app_settings")

    @pytest.mark.integration
    def test_settings_loaded(self):
        """
        BEHAVIOR_ID: APP_031
        BEHAVIOR: Settings object is loaded with expected attributes
        """
        assert settings is not None
        assert hasattr(settings, "app_name")
        assert hasattr(settings, "environment")

    @pytest.mark.integration
    def test_get_app_settings(self):
        """
        BEHAVIOR_ID: APP_032
        BEHAVIOR: get_app_settings returns settings
        """
        settings_result = main_module.get_app_settings()
        assert settings_result is not None


class TestDebugEndpoints:
    """Tests for debug endpoints."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_debug_echo_not_production(self):
        """
        BEHAVIOR_ID: APP_033
        BEHAVIOR: Debug echo endpoint works when not in production
        """
        with patch.object(
            type(main_module.settings),
            "is_production",
            new_callable=PropertyMock,
            return_value=False,
        ):
            result = await main_module.debug_echo()
            assert "msg" in result
            assert "timestamp" in result

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_debug_echo_production_blocked(self):
        """
        BEHAVIOR_ID: APP_034
        BEHAVIOR: Debug echo endpoint blocked in production
        """
        from fastapi import HTTPException

        with patch.object(
            type(main_module.settings),
            "is_production",
            new_callable=PropertyMock,
            return_value=True,
        ):
            with pytest.raises(HTTPException) as exc_info:
                await main_module.debug_echo()
            assert exc_info.value.status_code == 404

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_debug_echo_executable(self):
        """
        BEHAVIOR_ID: APP_035
        BEHAVIOR: Debug echo function is executable
        """
        with patch.object(
            type(main_module.settings),
            "is_production",
            new_callable=PropertyMock,
            return_value=False,
        ):
            result = await main_module.debug_echo()
            assert "msg" in result
            assert "timestamp" in result
            assert result["msg"] == "ok"


class TestCustomMetrics:
    """Tests for custom metrics endpoint."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_custom_metrics_no_auth(self):
        """
        BEHAVIOR_ID: APP_036
        BEHAVIOR: Custom metrics endpoint without auth returns 401
        """
        from fastapi import Request

        request = MagicMock(spec=Request)
        request.headers = {}

        # Get custom_metrics from health_app.routes
        custom_metrics_endpoint = None
        for route in health_app.routes:
            if hasattr(route, 'endpoint') and route.path == "/metrics/custom":
                custom_metrics_endpoint = route.endpoint
                break

        if custom_metrics_endpoint:
            response = await custom_metrics_endpoint(request)
            assert response.status_code == 401
        else:
            pytest.skip("custom_metrics endpoint not found on health_app")

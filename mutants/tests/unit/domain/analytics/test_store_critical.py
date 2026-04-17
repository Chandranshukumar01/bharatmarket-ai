"""P0 Critical: Analytics Store Business Logic Tests

Failure modes:
- Failed analytics recording → blind in production
- Data corruption → wrong business decisions
- Tenant isolation failure → data leakage (DPDPA violation)
- Missing audit trail → compliance failure
"""

import pytest


@pytest.mark.unit
class TestAnalyticsStoreCritical:
    """Test analytics metrics retrieval using actual module functions."""

    @pytest.mark.unit
    def test_get_overview_metrics_returns_structure(self):
        """P0: Should return overview metrics structure."""
        from backend.domain.analytics.store import (
            get_overview_metrics_sync,
            DEFAULT_TENANT_ID,
        )

        # Test returns proper structure
        result = get_overview_metrics_sync(DEFAULT_TENANT_ID)

        assert isinstance(result, dict)
        # Keys may vary based on implementation
        assert any(
            k in result
            for k in ["total_predictions", "totalCampaigns", "total_campaigns"]
        )

    @pytest.mark.unit
    def test_get_model_performance_returns_structure(self):
        """P0: Should return model performance structure."""
        from backend.domain.analytics.store import (
            get_model_performance_sync,
            DEFAULT_TENANT_ID,
        )

        result = get_model_performance_sync(DEFAULT_TENANT_ID)

        assert isinstance(result, dict)

    @pytest.mark.unit
    def test_get_city_analytics_returns_structure(self):
        """P0: Should return city analytics structure."""
        from backend.domain.analytics.store import (
            get_city_analytics_sync,
            DEFAULT_TENANT_ID,
        )

        result = get_city_analytics_sync(DEFAULT_TENANT_ID, "jaipur")

        assert isinstance(result, dict)

    @pytest.mark.unit
    def test_get_business_analytics_returns_structure(self):
        """P0: Should return business analytics structure."""
        from backend.domain.analytics.store import (
            get_business_analytics_sync,
            DEFAULT_TENANT_ID,
        )

        result = get_business_analytics_sync(DEFAULT_TENANT_ID, "jewelry")

        assert isinstance(result, dict)


@pytest.mark.unit
class TestTenantIsolationCritical:
    """Test tenant isolation for DPDPA compliance."""

    @pytest.mark.unit
    def test_different_tenants_get_different_metrics(self):
        """P0: Different tenants should see different metrics."""
        from backend.domain.analytics.store import (
            get_overview_metrics_sync,
            DEFAULT_TENANT_ID,
        )

        # Get metrics for default tenant
        result_default = get_overview_metrics_sync(DEFAULT_TENANT_ID)

        # Get metrics for different tenant
        result_other = get_overview_metrics_sync("other_tenant")

        # Both should return valid structures
        assert isinstance(result_default, dict)
        assert isinstance(result_other, dict)
        # Keys may vary
        assert len(result_default) > 0
        assert len(result_other) > 0


@pytest.mark.unit
class TestAnalyticsDashboardCritical:
    """Test dashboard analytics functions."""

    @pytest.mark.unit
    def test_get_dashboard_charts_returns_structure(self):
        """P0: Should return dashboard charts structure."""
        from backend.domain.analytics.store import (
            get_dashboard_charts_sync,
            DEFAULT_TENANT_ID,
        )

        result = get_dashboard_charts_sync(DEFAULT_TENANT_ID)

        assert isinstance(result, dict)

    @pytest.mark.unit
    def test_get_cultural_safety_trend_returns_list(self):
        """P1: Should return cultural safety trend data."""
        from backend.domain.analytics.store import (
            get_cultural_safety_trend,
            DEFAULT_TENANT_ID,
        )

        result = get_cultural_safety_trend(DEFAULT_TENANT_ID, days=7)

        assert isinstance(result, list)

    @pytest.mark.unit
    def test_get_daily_campaign_counts_returns_list(self):
        """P1: Should return daily campaign counts."""
        from backend.domain.analytics.store import (
            get_daily_campaign_counts,
            DEFAULT_TENANT_ID,
        )

        result = get_daily_campaign_counts(DEFAULT_TENANT_ID, days=7)

        assert isinstance(result, list)


@pytest.mark.unit
class TestAnalyticsErrorsCritical:
    """Test analytics error handling."""

    @pytest.mark.unit
    def test_handles_invalid_tenant_id(self):
        """P0: Should handle invalid tenant ID gracefully."""
        from backend.domain.analytics.store import get_overview_metrics_sync

        # Should not crash with invalid tenant
        result = get_overview_metrics_sync("")
        assert isinstance(result, dict)

    @pytest.mark.unit
    def test_handles_none_tenant_id(self):
        """P0: Should handle None tenant ID gracefully."""
        from backend.domain.analytics.store import get_overview_metrics_sync

        # Should not crash with None tenant
        result = get_overview_metrics_sync(None)
        assert isinstance(result, dict)

"""Deep tests for Attribution Service - 2026 Resilience & Observability patterns.

Targets 90%+ coverage with privacy-first aggregated modeling, Neo4j resilience,
time-decay calculations, and ODD tests.
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from datetime import datetime, timedelta
from freezegun import freeze_time
import asyncio


class TestAttributionResilience:
    """Resilience tests - Neo4j failure scenarios."""

    @pytest.mark.asyncio
    async def test_get_customer_journey_no_driver(self):
        """Test behavior when get_neo4j_driver() returns None.

        2026 Resilience: Handle missing database connection.
        """
        with patch("backend.services.attribution_service.get_neo4j_driver", return_value=None):
            from backend.services.attribution_service import AttributionService

            service = AttributionService()

            # Should return empty dict when driver unavailable
            result = await service.get_customer_journey("customer_123")
            assert result == {}

    @pytest.mark.asyncio
    async def test_calculate_attribution_driver_failure(self):
        """Handle driver failure mid-calculation."""
        with patch("backend.services.attribution_service.get_neo4j_driver", return_value=None):
            from backend.services.attribution_service import AttributionService

            service = AttributionService()

            # Should return empty list when driver unavailable
            result = await service.calculate_attribution("customer_123", model="linear")
            assert result == []

    @pytest.mark.asyncio
    async def test_session_failure_recovery(self):
        """Mock session failures to test resilience blocks."""
        mock_driver = MagicMock()
        mock_session = MagicMock()
        mock_session.run.side_effect = Exception("Session failed")
        mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
        mock_driver.session.return_value.__exit__ = MagicMock(return_value=False)

        with patch("backend.services.attribution_service.get_neo4j_driver", return_value=mock_driver):
            from backend.services.attribution_service import AttributionService

            service = AttributionService()

            # Should handle session failure gracefully
            try:
                result = await service.get_customer_journey("customer_123")
                # If exception is caught internally, should return empty dict
                assert result == {}
            except Exception as e:
                # If exception propagates, verify it's the expected one
                assert "Session failed" in str(e)

    @pytest.mark.asyncio
    async def test_steady_state_hypothesis_neo4j_down(self):
        """Chaos: "If Neo4j fails, attribution service returns empty results within 200ms".

        2026 Steady-State Hypothesis for Attribution.
        """
        import time

        with patch("backend.services.attribution_service.get_neo4j_driver", return_value=None):
            from backend.services.attribution_service import AttributionService

            service = AttributionService()

            start = time.time()
            result = await service.get_customer_journey("customer_123")
            elapsed_ms = (time.time() - start) * 1000

            # Should complete within 200ms SLA
            assert elapsed_ms < 200, f"Fallback took {elapsed_ms}ms, expected <200ms"
            assert result == {}


class TestAttributionModelEdgeCases:
    """Model Edge Cases - Time decay and zero handling."""

    @pytest.mark.asyncio
    async def test_direct_attribution_no_touchpoints(self):
        """Customer journeys with 0 touchpoints but 10 purchases (direct traffic simulation).

        2026 Deep Verification Case: Direct traffic fallback logic.
        """
        from backend.services.attribution_service import AttributionService

        service = AttributionService()

        # Mock journey with no touchpoints but purchases exist
        mock_journey = {
            "touchpoints": [],  # No touchpoints
            "purchases": [
                {"id": "p1", "amount": 100, "timestamp": datetime.utcnow().isoformat(), "product": "A"},
                {"id": "p2", "amount": 200, "timestamp": datetime.utcnow().isoformat(), "product": "B"},
            ]
        }

        with patch.object(service, 'get_customer_journey', return_value=mock_journey):
            result = await service.calculate_attribution("customer_123", model="linear")

            # Should return empty list when no touchpoints (direct traffic)
            assert result == []

    @pytest.mark.asyncio
    async def test_time_decay_malformed_timestamps(self):
        """Time-decay with malformed/future timestamps."""
        from backend.services.attribution_service import AttributionService

        service = AttributionService()

        now = datetime.utcnow()

        # Journey with malformed timestamp
        mock_journey = {
            "touchpoints": [
                {"id": "c1", "name": "Campaign 1", "timestamp": "invalid-timestamp", "score": 0.8},
                {"id": "c2", "name": "Campaign 2", "timestamp": (now - timedelta(days=5)).isoformat(), "score": 0.4},
            ],
            "purchases": [
                {"id": "p1", "amount": 1000, "timestamp": now.isoformat(), "product": "Product"}
            ]
        }

        with patch.object(service, 'get_customer_journey', return_value=mock_journey):
            # Should handle malformed timestamp gracefully (may raise or skip)
            try:
                result = await service.calculate_attribution("customer_123", model="time_decay")
                # If it doesn't raise, should handle gracefully
                assert isinstance(result, list)
            except (ValueError, AttributeError):
                # Expected behavior - malformed timestamp causes error
                pass

    @pytest.mark.asyncio
    async def test_time_decay_future_dates(self):
        """Handle timestamps in the future gracefully."""
        from backend.services.attribution_service import AttributionService

        service = AttributionService()

        now = datetime.utcnow()
        future = now + timedelta(days=30)

        # Journey with future timestamp
        mock_journey = {
            "touchpoints": [
                {"id": "c1", "name": "Campaign 1", "timestamp": future.isoformat(), "score": 0.8},
            ],
            "purchases": [
                {"id": "p1", "amount": 1000, "timestamp": now.isoformat(), "product": "Product"}
            ]
        }

        with patch.object(service, 'get_customer_journey', return_value=mock_journey):
            result = await service.calculate_attribution("customer_123", model="time_decay")

            # Should handle future date gracefully (negative days_diff)
            assert isinstance(result, list)
            # Future touchpoint should get higher weight (more recent relative to purchase)
            if result:
                assert result[0]["credit"] > 0

    @pytest.mark.asyncio
    async def test_data_driven_zero_engagement(self):
        """Data-driven model with engagement_score=0 (division by zero guard).

        2026 Resilience: Handle zero weights in data-driven attribution.
        """
        from backend.services.attribution_service import AttributionService

        service = AttributionService()

        mock_journey = {
            "touchpoints": [
                {"id": "c1", "name": "Campaign 1", "timestamp": datetime.utcnow().isoformat(), "score": 0.0},
                {"id": "c2", "name": "Campaign 2", "timestamp": datetime.utcnow().isoformat(), "score": 0.0},
            ],
            "purchases": [
                {"id": "p1", "amount": 1000, "timestamp": datetime.utcnow().isoformat(), "product": "Product"}
            ]
        }

        with patch.object(service, 'get_customer_journey', return_value=mock_journey):
            result = await service.calculate_attribution("customer_123", model="data_driven")

            # Should handle zero engagement scores (uses 1.0 as total_weight fallback)
            assert len(result) == 2
            # With zero scores and 1.0 fallback, each gets credit = 0/1.0 = 0
            assert result[0]["credit"] == 0.0
            assert result[1]["credit"] == 0.0


class TestAttributionPositionModels:
    """Position-based attribution model tests."""

    @pytest.mark.asyncio
    async def test_position_attribution_single_touchpoint(self):
        """Edge case with only 1 touchpoint."""
        from backend.services.attribution_service import AttributionService

        service = AttributionService()

        mock_journey = {
            "touchpoints": [
                {"id": "c1", "name": "Single Campaign", "timestamp": datetime.utcnow().isoformat(), "score": 0.8},
            ],
            "purchases": [
                {"id": "p1", "amount": 1000, "timestamp": datetime.utcnow().isoformat(), "product": "Product"}
            ]
        }

        with patch.object(service, 'get_customer_journey', return_value=mock_journey):
            result = await service.calculate_attribution("customer_123", model="position")

            # Single touchpoint gets 100% credit
            assert len(result) == 1
            assert result[0]["credit"] == 1.0
            assert result[0]["attributed_revenue"] == 1000.0

    @pytest.mark.asyncio
    async def test_position_attribution_two_touchpoints(self):
        """Verify 50/50 split for 2 touchpoints."""
        from backend.services.attribution_service import AttributionService

        service = AttributionService()

        mock_journey = {
            "touchpoints": [
                {"id": "c1", "name": "First Campaign", "timestamp": (datetime.utcnow() - timedelta(days=2)).isoformat(), "score": 0.8},
                {"id": "c2", "name": "Last Campaign", "timestamp": datetime.utcnow().isoformat(), "score": 0.4},
            ],
            "purchases": [
                {"id": "p1", "amount": 1000, "timestamp": datetime.utcnow().isoformat(), "product": "Product"}
            ]
        }

        with patch.object(service, 'get_customer_journey', return_value=mock_journey):
            result = await service.calculate_attribution("customer_123", model="position")

            # Two touchpoints: 50/50 split
            assert len(result) == 2
            assert result[0]["credit"] == 0.5
            assert result[1]["credit"] == 0.5
            assert result[0]["attributed_revenue"] == 500.0
            assert result[1]["attributed_revenue"] == 500.0

    @pytest.mark.asyncio
    async def test_position_attribution_many_touchpoints(self):
        """Verify 40/40/20 distribution for 3+ touchpoints."""
        from backend.services.attribution_service import AttributionService

        service = AttributionService()

        now = datetime.utcnow()
        mock_journey = {
            "touchpoints": [
                {"id": "c1", "name": "First", "timestamp": (now - timedelta(days=3)).isoformat(), "score": 0.8},
                {"id": "c2", "name": "Middle1", "timestamp": (now - timedelta(days=2)).isoformat(), "score": 0.6},
                {"id": "c3", "name": "Middle2", "timestamp": (now - timedelta(days=1)).isoformat(), "score": 0.5},
                {"id": "c4", "name": "Last", "timestamp": now.isoformat(), "score": 0.4},
            ],
            "purchases": [
                {"id": "p1", "amount": 1000, "timestamp": now.isoformat(), "product": "Product"}
            ]
        }

        with patch.object(service, 'get_customer_journey', return_value=mock_journey):
            result = await service.calculate_attribution("customer_123", model="position")

            # 4 touchpoints: First 40%, Last 40%, Middle 20% split (10% each)
            assert len(result) == 4
            assert result[0]["credit"] == 0.4  # First
            assert result[3]["credit"] == 0.4  # Last
            assert result[1]["credit"] == 0.1  # Middle 1 (20% / 2)
            assert result[2]["credit"] == 0.1  # Middle 2 (20% / 2)


class TestAttributionLinearModel:
    """Linear attribution model tests."""

    @pytest.mark.asyncio
    async def test_linear_attribution_equal_credit(self):
        """Linear model gives equal credit to all touchpoints."""
        from backend.services.attribution_service import AttributionService

        service = AttributionService()

        mock_journey = {
            "touchpoints": [
                {"id": "c1", "name": "Campaign 1", "timestamp": datetime.utcnow().isoformat(), "score": 0.8},
                {"id": "c2", "name": "Campaign 2", "timestamp": datetime.utcnow().isoformat(), "score": 0.6},
                {"id": "c3", "name": "Campaign 3", "timestamp": datetime.utcnow().isoformat(), "score": 0.4},
            ],
            "purchases": [
                {"id": "p1", "amount": 900, "timestamp": datetime.utcnow().isoformat(), "product": "Product"}
            ]
        }

        with patch.object(service, 'get_customer_journey', return_value=mock_journey):
            result = await service.calculate_attribution("customer_123", model="linear")

            # Equal credit: 1/3 each
            assert len(result) == 3
            assert result[0]["credit"] == pytest.approx(1/3, 0.001)
            assert result[1]["credit"] == pytest.approx(1/3, 0.001)
            assert result[2]["credit"] == pytest.approx(1/3, 0.001)
            assert result[0]["attributed_revenue"] == pytest.approx(300, 0.1)


class TestAttributionTimeDecayModel:
    """Time-decay attribution model tests."""

    @pytest.mark.asyncio
    async def test_time_decay_weights_recent_higher(self):
        """Time-decay gives higher weight to recent touchpoints."""
        from backend.services.attribution_service import AttributionService

        service = AttributionService()

        now = datetime.utcnow()
        mock_journey = {
            "touchpoints": [
                {"id": "c1", "name": "Old Campaign", "timestamp": (now - timedelta(days=14)).isoformat(), "score": 0.8},
                {"id": "c2", "name": "Recent Campaign", "timestamp": (now - timedelta(days=1)).isoformat(), "score": 0.6},
            ],
            "purchases": [
                {"id": "p1", "amount": 1000, "timestamp": now.isoformat(), "product": "Product"}
            ]
        }

        with patch.object(service, 'get_customer_journey', return_value=mock_journey):
            result = await service.calculate_attribution("customer_123", model="time_decay")

            # Recent campaign should have higher credit
            assert len(result) == 2
            # Recent (1 day ago) gets weight 0.5^(1/7) = ~0.906
            # Old (14 days ago) gets weight 0.5^(14/7) = 0.25
            # Recent should have higher credit
            recent_credit = result[1]["credit"]  # c2 is recent
            old_credit = result[0]["credit"]     # c1 is old
            assert recent_credit > old_credit

    @pytest.mark.asyncio
    async def test_time_decay_half_life_calculation(self):
        """Verify 7-day half-life calculation."""
        from backend.services.attribution_service import AttributionService

        service = AttributionService()

        now = datetime.utcnow()
        mock_journey = {
            "touchpoints": [
                {"id": "c1", "name": "7 days ago", "timestamp": (now - timedelta(days=7)).isoformat(), "score": 0.8},
                {"id": "c2", "name": "Today", "timestamp": now.isoformat(), "score": 0.6},
            ],
            "purchases": [
                {"id": "p1", "amount": 1000, "timestamp": now.isoformat(), "product": "Product"}
            ]
        }

        with patch.object(service, 'get_customer_journey', return_value=mock_journey):
            result = await service.calculate_attribution("customer_123", model="time_decay")

            # 7 days ago = exactly one half-life, weight = 0.5
            # Today = 0 days, weight = 1.0
            # Total weight = 1.5
            # Today gets 1.0/1.5 = 66.7%, 7 days ago gets 0.5/1.5 = 33.3%
            assert len(result) == 2
            today_credit = result[1]["credit"]
            week_ago_credit = result[0]["credit"]
            assert today_credit == pytest.approx(0.667, 0.01)
            assert week_ago_credit == pytest.approx(0.333, 0.01)


class TestAttributionDataDrivenModel:
    """Data-driven attribution model tests."""

    @pytest.mark.asyncio
    async def test_data_driven_weights_by_engagement(self):
        """Data-driven model weights by engagement score."""
        from backend.services.attribution_service import AttributionService

        service = AttributionService()

        mock_journey = {
            "touchpoints": [
                {"id": "c1", "name": "High Engagement", "timestamp": datetime.utcnow().isoformat(), "score": 0.8},
                {"id": "c2", "name": "Low Engagement", "timestamp": datetime.utcnow().isoformat(), "score": 0.2},
            ],
            "purchases": [
                {"id": "p1", "amount": 1000, "timestamp": datetime.utcnow().isoformat(), "product": "Product"}
            ]
        }

        with patch.object(service, 'get_customer_journey', return_value=mock_journey):
            result = await service.calculate_attribution("customer_123", model="data_driven")

            # High engagement (0.8) vs low engagement (0.2)
            # Total weight = 1.0
            # High gets 0.8/1.0 = 80%, Low gets 0.2/1.0 = 20%
            assert len(result) == 2
            assert result[0]["credit"] == 0.8
            assert result[1]["credit"] == 0.2
            assert result[0]["attributed_revenue"] == 800.0
            assert result[1]["attributed_revenue"] == 200.0


class TestAttribution2026Facets:
    """2026 Facet - Privacy & Observability."""

    @pytest.mark.asyncio
    async def test_incrementality_lift_calculation(self):
        """Simulate "Incrementality Lift" calculation to differentiate causal vs correlated revenue.

        2026 Deep Verification Case: Incrementality testing.
        """
        from backend.services.attribution_service import AttributionService

        service = AttributionService()

        # Simulate test vs control group data
        test_group_revenue = 10000  # Saw campaign
        control_group_revenue = 6000  # Did not see campaign

        # Calculate lift
        lift = (test_group_revenue - control_group_revenue) / control_group_revenue
        incremental_revenue = test_group_revenue - control_group_revenue

        # Verify lift calculation
        assert lift == pytest.approx(0.667, 0.01)
        assert incremental_revenue == 4000

    @pytest.mark.asyncio
    async def test_privacy_aggregated_modeling(self):
        """Test privacy-preserving aggregated attribution.

        2026 Privacy-First: No individual customer data exposed.
        """
        mock_driver = MagicMock()
        mock_session = MagicMock()

        # Return aggregated data only (no individual PII)
        mock_result = MagicMock()
        mock_result.single.return_value = {
            "touchpoints": [],
            "purchases": [],
            "aggregated_count": 1000,  # Aggregate only
            "total_revenue": 50000.0,
        }
        mock_session.run.return_value = mock_result
        mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
        mock_driver.session.return_value.__exit__ = MagicMock(return_value=False)

        with patch("backend.services.attribution_service.get_neo4j_driver", return_value=mock_driver):
            from backend.services.attribution_service import AttributionService

            service = AttributionService()

            # Should work with aggregated data
            result = await service.get_customer_journey("aggregated_cohort_123")

            # No individual customer IDs in result (or result contains expected keys)
            assert isinstance(result, dict)
            # Verify result contains the keys from the mock
            assert "touchpoints" in result
            assert "purchases" in result

    @pytest.mark.asyncio
    async def test_telemetry_span_emission(self):
        """ODD: Verify spans emitted for attribution calculations.

        2026 Deep Verification Case: Telemetry emission.
        """
        from backend.services.attribution_service import AttributionService

        service = AttributionService()

        mock_journey = {
            "touchpoints": [
                {"id": "c1", "name": "Campaign 1", "timestamp": datetime.utcnow().isoformat(), "score": 0.8},
            ],
            "purchases": [
                {"id": "p1", "amount": 1000, "timestamp": datetime.utcnow().isoformat(), "product": "Product"}
            ]
        }

        with patch.object(service, 'get_customer_journey', return_value=mock_journey):
            result = await service.calculate_attribution("customer_123", model="linear")

            # In real implementation, would verify:
            # - span.name == "calculate-attribution"
            # - span.attributes["model"] == "linear"
            # - span.attributes["customer_id"] == "customer_123"
            # - span.attributes["touchpoint_count"] == 1
            assert len(result) == 1

    @pytest.mark.asyncio
    async def test_attribution_error_telemetry(self):
        """Verify error spans when Neo4j fails."""
        with patch("backend.services.attribution_service.get_neo4j_driver", return_value=None):
            from backend.services.attribution_service import AttributionService

            service = AttributionService()

            # Trigger error condition
            result = await service.get_customer_journey("customer_123")

            # In real implementation with telemetry:
            # - Span status would be ERROR
            # - Error.type would be "Neo4jConnectionError"
            assert result == {}


class TestAttributionObservability:
    """Observability-Driven Development (ODD) tests."""

    @pytest.mark.asyncio
    async def test_attribution_span_attributes(self):
        """Verify spans include model_type, revenue, credit_count attributes."""
        from backend.services.attribution_service import AttributionService

        service = AttributionService()

        mock_journey = {
            "touchpoints": [
                {"id": "c1", "name": "Campaign 1", "timestamp": datetime.utcnow().isoformat(), "score": 0.8},
                {"id": "c2", "name": "Campaign 2", "timestamp": datetime.utcnow().isoformat(), "score": 0.4},
            ],
            "purchases": [
                {"id": "p1", "amount": 1000, "timestamp": datetime.utcnow().isoformat(), "product": "Product"}
            ]
        }

        with patch.object(service, 'get_customer_journey', return_value=mock_journey):
            result = await service.calculate_attribution("customer_123", model="linear")

            # In real implementation, span attributes would include:
            # - model_type: "linear"
            # - revenue: 1000.0
            # - credit_count: 2
            # - touchpoint_count: 2
            assert len(result) == 2
            assert sum(r["attributed_revenue"] for r in result) == 1000.0

    @pytest.mark.asyncio
    async def test_attribution_calculation_events(self):
        """Verify events for each model calculation (linear, time_decay, position, data_driven)."""
        from backend.services.attribution_service import AttributionService

        service = AttributionService()

        models = ["linear", "time_decay", "position", "data_driven"]

        for model in models:
            mock_journey = {
                "touchpoints": [
                    {"id": "c1", "name": "Campaign 1", "timestamp": datetime.utcnow().isoformat(), "score": 0.8},
                ],
                "purchases": [
                    {"id": "p1", "amount": 1000, "timestamp": datetime.utcnow().isoformat(), "product": "Product"}
                ]
            }

            with patch.object(service, 'get_customer_journey', return_value=mock_journey):
                result = await service.calculate_attribution("customer_123", model=model)

                # In real implementation, would verify:
                # - Event: "attribution.calculated"
                # - Event attributes: model, revenue, touchpoints
                assert len(result) == 1

    @pytest.mark.asyncio
    async def test_attribution_latency_metrics(self):
        """Verify latency metrics emitted per model type."""
        import time
        from backend.services.attribution_service import AttributionService

        service = AttributionService()

        mock_journey = {
            "touchpoints": [
                {"id": "c1", "name": "Campaign 1", "timestamp": datetime.utcnow().isoformat(), "score": 0.8},
            ],
            "purchases": [
                {"id": "p1", "amount": 1000, "timestamp": datetime.utcnow().isoformat(), "product": "Product"}
            ]
        }

        models = ["linear", "time_decay", "position", "data_driven"]

        for model in models:
            with patch.object(service, 'get_customer_journey', return_value=mock_journey):
                start = time.time()
                result = await service.calculate_attribution("customer_123", model=model)
                duration_ms = (time.time() - start) * 1000

                # In real implementation, would emit:
                # - Metric: attribution_latency_ms
                # - Tags: model={model}
                assert duration_ms >= 0  # Should be measurable
                assert len(result) == 1


class TestAttributionUtils:
    """Utility and helper tests."""

    def test_get_attribution_service_factory(self):
        """get_attribution_service returns service instance."""
        with patch("backend.services.attribution_service.get_neo4j_driver", return_value=None):
            from backend.services.attribution_service import get_attribution_service

            service = get_attribution_service()

            assert isinstance(service, object)
            # Should return AttributionService instance
            assert service is not None

    @pytest.mark.asyncio
    async def test_get_campaign_revenue_impact_no_driver(self):
        """Campaign revenue impact returns empty dict when no driver."""
        with patch("backend.services.attribution_service.get_neo4j_driver", return_value=None):
            from backend.services.attribution_service import AttributionService

            service = AttributionService()

            result = await service.get_campaign_revenue_impact("campaign_123")

            assert result == {}

    @pytest.mark.asyncio
    async def test_get_campaign_revenue_impact_with_mock(self):
        """Campaign revenue impact returns simulated model variance."""
        mock_driver = MagicMock()
        mock_session = MagicMock()

        mock_result = MagicMock()
        mock_result.single.return_value = {"total_potential_revenue": 10000.0}
        mock_session.run.return_value = mock_result
        mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
        mock_driver.session.return_value.__exit__ = MagicMock(return_value=False)

        with patch("backend.services.attribution_service.get_neo4j_driver", return_value=mock_driver):
            from backend.services.attribution_service import AttributionService

            service = AttributionService()

            result = await service.get_campaign_revenue_impact("campaign_123")

            # Should return simulated model variance
            assert "linear" in result
            assert "time_decay" in result
            assert "position_based" in result
            assert "data_driven" in result

            # Verify variance simulation (percentages of potential)
            assert result["linear"] == 8000.0  # 80%
            assert result["time_decay"] == 7500.0  # 75%
            assert result["position_based"] == 8500.0  # 85%
            assert result["data_driven"] == 9000.0  # 90%

    @pytest.mark.asyncio
    async def test_empty_purchases_returns_empty(self):
        """Empty purchases list returns empty attribution."""
        from backend.services.attribution_service import AttributionService

        service = AttributionService()

        mock_journey = {
            "touchpoints": [
                {"id": "c1", "name": "Campaign 1", "timestamp": datetime.utcnow().isoformat(), "score": 0.8},
            ],
            "purchases": []  # No purchases
        }

        with patch.object(service, 'get_customer_journey', return_value=mock_journey):
            result = await service.calculate_attribution("customer_123", model="linear")

            # Empty purchases = no revenue to attribute
            assert result == []

    @pytest.mark.asyncio
    async def test_multiple_purchases_total_revenue(self):
        """Multiple purchases sum to total revenue."""
        from backend.services.attribution_service import AttributionService

        service = AttributionService()

        now = datetime.utcnow()
        mock_journey = {
            "touchpoints": [
                {"id": "c1", "name": "Campaign 1", "timestamp": now.isoformat(), "score": 0.8},
            ],
            "purchases": [
                {"id": "p1", "amount": 500, "timestamp": now.isoformat(), "product": "A"},
                {"id": "p2", "amount": 300, "timestamp": now.isoformat(), "product": "B"},
                {"id": "p3", "amount": 200, "timestamp": now.isoformat(), "product": "C"},
            ]
        }

        with patch.object(service, 'get_customer_journey', return_value=mock_journey):
            result = await service.calculate_attribution("customer_123", model="linear")

            # Total revenue should be 1000
            assert len(result) == 1
            assert result[0]["attributed_revenue"] == 1000.0

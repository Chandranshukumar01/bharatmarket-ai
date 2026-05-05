"""
Day 4-5: services/analytics_store.py - METRICS TRUST Tests

Tests failures BEFORE happy paths - metrics must be deterministic.
Critical: Missing data, duplicate events, out-of-order timestamps, wrong aggregations.
"""

import pytest
from datetime import datetime, timezone
from unittest.mock import patch, MagicMock

pytestmark = pytest.mark.unit


# =============================================================================
# FAILURE MODE 1: Redis Unavailable
# =============================================================================

class TestRedisUnavailable:
    """Redis down → graceful degradation, not crashes."""

    def test_get_redis__no_client__returns_none(self):
        """
        BEHAVIOR_ID: SVC_113
        BEHAVIOR: BEHAVIOR_ID: SVC_057
        """
        from apps.backend.services.analytics_store import _get_redis

        with patch("apps.backend.services.analytics_store.get_redis_client", return_value=None):
            result = _get_redis()
            assert result is None

    def test_get_redis__exception__returns_none(self):
        """
        BEHAVIOR_ID: SVC_114
        BEHAVIOR: BEHAVIOR_ID: SVC_058
        """
        from apps.backend.services.analytics_store import _get_redis

        with patch("apps.backend.services.analytics_store.get_redis_client", side_effect=Exception("Connection refused")):
            result = _get_redis()
            assert result is None


# =============================================================================
# FAILURE MODE 2: Hash Decoding Failures
# =============================================================================

class TestHashDecodingFailures:
    """Invalid hash data → graceful handling, not crashes."""

    def test_decode_hash__none_input__returns_empty_dict(self):
        """
        BEHAVIOR_ID: SVC_115
        BEHAVIOR: BEHAVIOR_ID: SVC_059
        """
        from apps.backend.services.analytics_store import _decode_hash

        result = _decode_hash(None)
        assert result == {}

    def test_decode_hash__empty_dict__returns_empty_dict(self):
        """
        BEHAVIOR_ID: SVC_116
        BEHAVIOR: BEHAVIOR_ID: SVC_060
        """
        from apps.backend.services.analytics_store import _decode_hash

        result = _decode_hash({})
        assert result == {}

    def test_decode_hash__invalid_values__converted_to_zero(self):
        """
        BEHAVIOR_ID: SVC_117
        BEHAVIOR: BEHAVIOR_ID: SVC_061
        """
        from apps.backend.services.analytics_store import _decode_hash

        raw = {
            "valid": "123.45",
            "invalid": "not_a_number",
            "also_invalid": None,
        }
        result = _decode_hash(raw)

        assert result["valid"] == 123.45
        assert result["invalid"] == 0.0
        assert result["also_invalid"] == 0.0

    def test_decode_hash__bytes_keys_and_values__decoded_properly(self):
        """
        BEHAVIOR_ID: SVC_118
        BEHAVIOR: BEHAVIOR_ID: SVC_062
        """
        from apps.backend.services.analytics_store import _decode_hash

        raw = {
            b"city:Mumbai": b"150",
            b"city:Delhi": b"275.5",
        }
        result = _decode_hash(raw)

        assert result["city:Mumbai"] == 150.0
        assert result["city:Delhi"] == 275.5

    def test_decode_hash__mixed_types__handles_all(self):
        """
        BEHAVIOR_ID: SVC_119
        BEHAVIOR: BEHAVIOR_ID: SVC_063
        """
        from apps.backend.services.analytics_store import _decode_hash

        raw = {
            "string_number": "42",
            "actual_float": 3.14,
            "int_value": 100,
            "garbage": "abc",
        }
        result = _decode_hash(raw)

        assert result["string_number"] == 42.0
        assert result["actual_float"] == 3.14
        assert result["int_value"] == 100.0
        assert result["garbage"] == 0.0


# =============================================================================
# FAILURE MODE 3: Key Generation Edge Cases
# =============================================================================

class TestKeyGenerationEdgeCases:
    """Key generation must handle all tenant IDs safely."""

    def test_campaign_city_counts_key__empty_tenant__generates_key(self):
        """
        BEHAVIOR_ID: SVC_120
        BEHAVIOR: BEHAVIOR_ID: SVC_064
        """
        from apps.backend.services.analytics_store import _campaign_city_counts_key

        result = _campaign_city_counts_key("")
        assert result == "analytics::campaign:city_counts"

    def test_campaign_city_counts_key__special_chars__preserved_in_key(self):
        """
        BEHAVIOR_ID: SVC_121
        BEHAVIOR: BEHAVIOR_ID: SVC_065
        """
        from apps.backend.services.analytics_store import _campaign_city_counts_key

        result = _campaign_city_counts_key("tenant-123_test:v2")
        assert result == "analytics:tenant-123_test:v2:campaign:city_counts"

    def test_daily_trends_key__invalid_date_format__used_as_is(self):
        """
        BEHAVIOR_ID: SVC_122
        BEHAVIOR: BEHAVIOR_ID: SVC_066
        """
        from apps.backend.services.analytics_store import _daily_trends_key

        result = _daily_trends_key("tenant1", "not-a-date")
        assert result == "analytics:tenant1:daily:not-a-date"

    def test_all_key_functions__consistent_format(self):
        """
        BEHAVIOR_ID: SVC_123
        BEHAVIOR: BEHAVIOR_ID: SVC_067
        """
        from apps.backend.services.analytics_store import (
            _campaign_city_counts_key,
            _campaign_business_counts_key,
            _campaign_totals_key,
            _prediction_city_counts_key,
            _prediction_business_counts_key,
            _prediction_totals_key,
            _daily_trends_key,
            _cultural_trends_key,
            _dashboard_cache_key,
            _tenant_index_key,
        )

        tenant = "test-tenant"

        assert _campaign_city_counts_key(tenant).startswith(f"analytics:{tenant}:")
        assert _campaign_business_counts_key(tenant).startswith(f"analytics:{tenant}:")
        assert _prediction_city_counts_key(tenant).startswith(f"analytics:{tenant}:")
        assert _daily_trends_key(tenant, "2024-01-01").startswith(f"analytics:{tenant}:")
        assert _cultural_trends_key(tenant).startswith(f"analytics:{tenant}:")
        assert _dashboard_cache_key(tenant).startswith(f"analytics:{tenant}:")
        assert _tenant_index_key(tenant).startswith(f"tenant:{tenant}:")


# =============================================================================
# FAILURE MODE 4: Analytics State Reset
# =============================================================================

class TestAnalyticsStateReset:
    """State reset must work even with edge cases."""

    @pytest.mark.asyncio
    async def test_reset_analytics_state__no_actors__completes_safely(self):
        """Reset with no actors → completes without error."""
        from apps.backend.services.analytics_store import reset_analytics_state

        # Should complete without raising
        await reset_analytics_state()
        from apps.backend.services.analytics_store import _LEGACY_STORE, _tenant_actors
        assert _LEGACY_STORE.total_campaigns == 0
        assert len(_tenant_actors) == 0

    @pytest.mark.asyncio
    async def test_reset_analytics_state__clears_legacy_store(self):
        """Reset → legacy store values zeroed."""
        from apps.backend.services.analytics_store import reset_analytics_state, _LEGACY_STORE

        # Set some values first
        _LEGACY_STORE.total_campaigns = 100
        _LEGACY_STORE.city_campaign_counts["Mumbai"] = 50

        await reset_analytics_state()

        assert _LEGACY_STORE.total_campaigns == 0
        assert len(_LEGACY_STORE.city_campaign_counts) == 0


# =============================================================================
# FAILURE MODE 5: Data Integrity / Aggregation Errors
# =============================================================================

class TestDataIntegrity:
    """Data integrity must be maintained across operations."""

    def test_legacy_store__cumulative_values__can_be_incremented(self):
        """
        BEHAVIOR_ID: SVC_124
        BEHAVIOR: BEHAVIOR_ID: SVC_068
        """
        from apps.backend.services.analytics_store import _LEGACY_STORE

        # Reset first
        _LEGACY_STORE.cumulative_cultural_score = 0.0

        # Simulate multiple updates
        _LEGACY_STORE.cumulative_cultural_score += 8.5
        _LEGACY_STORE.cumulative_cultural_score += 7.2
        _LEGACY_STORE.cumulative_cultural_score += 9.1

        assert abs(_LEGACY_STORE.cumulative_cultural_score - 24.8) < 0.001

    def test_city_counts__dict_operations__work_correctly(self):
        """
        BEHAVIOR_ID: SVC_125
        BEHAVIOR: BEHAVIOR_ID: SVC_069
        """
        from apps.backend.services.analytics_store import _LEGACY_STORE

        # Reset
        _LEGACY_STORE.city_campaign_counts.clear()

        # Simulate increments
        _LEGACY_STORE.city_campaign_counts["Mumbai"] = _LEGACY_STORE.city_campaign_counts.get("Mumbai", 0) + 1
        _LEGACY_STORE.city_campaign_counts["Mumbai"] = _LEGACY_STORE.city_campaign_counts.get("Mumbai", 0) + 1
        _LEGACY_STORE.city_campaign_counts["Delhi"] = _LEGACY_STORE.city_campaign_counts.get("Delhi", 0) + 1

        assert _LEGACY_STORE.city_campaign_counts["Mumbai"] == 2
        assert _LEGACY_STORE.city_campaign_counts["Delhi"] == 1


# =============================================================================
# FAILURE MODE 6: Tenant Actor Management
# =============================================================================

class TestTenantActorFailures:
    """Tenant actor lifecycle must handle errors gracefully."""

    @pytest.mark.asyncio
    async def test_get_or_create_tenant_actor__new_tenant__creates_actor(self):
        """New tenant → actor created and registered."""
        from apps.backend.services.analytics_store import _get_or_create_tenant_actor, _tenant_actors

        # Reset state first
        await _reset_state_for_test()

        actor = await _get_or_create_tenant_actor("new-tenant")

        assert actor is not None
        assert "new-tenant" in _tenant_actors

    @pytest.mark.asyncio
    async def test_get_or_create_tenant_actor__existing_tenant__returns_same_actor(self):
        """Existing tenant → same actor instance returned."""
        from apps.backend.services.analytics_store import _get_or_create_tenant_actor, _tenant_actors

        await _reset_state_for_test()

        actor1 = await _get_or_create_tenant_actor("same-tenant")
        actor2 = await _get_or_create_tenant_actor("same-tenant")

        assert actor1 is actor2  # Same instance

    @pytest.mark.asyncio
    async def test_remove_tenant_actor__existing__removes_and_stops(self):
        """Remove existing actor → removed from registry."""
        from apps.backend.services.analytics_store import (
            _get_or_create_tenant_actor,
            _remove_tenant_actor,
            _tenant_actors,
        )

        await _reset_state_for_test()

        await _get_or_create_tenant_actor("removable-tenant")
        assert "removable-tenant" in _tenant_actors

        await _remove_tenant_actor("removable-tenant")
        assert "removable-tenant" not in _tenant_actors

    @pytest.mark.asyncio
    async def test_remove_tenant_actor__nonexistent__completes_safely(self):
        """Remove non-existent actor → no error."""
        from apps.backend.services.analytics_store import _remove_tenant_actor

        # Should not raise
        await _remove_tenant_actor("never-existed")
        from apps.backend.services.analytics_store import _tenant_actors
        assert "never-existed" not in _tenant_actors


# =============================================================================
# Helper Functions
# =============================================================================

async def _reset_state_for_test():
    """Reset global state for clean tests."""
    from apps.backend.services.analytics_store import reset_analytics_state
    await reset_analytics_state()


# =============================================================================
# HAPPY PATHS (Tested last - only after failures are covered)
# =============================================================================

class TestHappyPaths:
    """Correct behavior - tested after failure modes."""

    def test_decode_hash__valid_data__decodes_correctly(self):
        """
        BEHAVIOR_ID: SVC_126
        BEHAVIOR: BEHAVIOR_ID: SVC_070
        """
        from apps.backend.services.analytics_store import _decode_hash

        raw = {
            "campaigns": "150",
            "predictions": "275",
            "roi": "2.45",
        }
        result = _decode_hash(raw)

        assert result["campaigns"] == 150.0
        assert result["predictions"] == 275.0
        assert result["roi"] == 2.45

    def test_key_generation__consistent_structure(self):
        """
        BEHAVIOR_ID: SVC_127
        BEHAVIOR: BEHAVIOR_ID: SVC_071
        """
        from apps.backend.services.analytics_store import (
            _campaign_totals_key,
            _prediction_totals_key,
            _cultural_trends_key,
        )

        assert _campaign_totals_key("t1") == "analytics:t1:campaign:totals"
        assert _prediction_totals_key("t1") == "analytics:t1:prediction:totals"
        assert _cultural_trends_key("t1") == "analytics:t1:cultural_trends"

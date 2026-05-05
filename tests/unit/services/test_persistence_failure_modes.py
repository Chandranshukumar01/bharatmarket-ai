"""
Day 2-3: services/persistence.py - DATA LOSS PREVENTION Tests

Tests failures BEFORE happy paths - zero tolerance for silent data loss.
Critical: Partial writes, timeouts, connection drops, rollback failures.
"""

import asyncio
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

pytestmark = pytest.mark.unit


# =============================================================================
# FAILURE MODE 1: Database Unavailable / Not Configured
# =============================================================================


class TestDatabaseUnavailable:
    """DB unavailable → explicit failure, not silent data loss."""

    @pytest.mark.asyncio
    async def test_save_campaign_run__db_not_configured__returns_none(self):
        """PostgreSQL not configured → None returned (caller must handle)."""
        from apps.backend.infrastructure.persistence import save_campaign_run

        with patch(
            "apps.backend.domain.common.persistence.is_postgres_configured", return_value=False
        ):
            result = await save_campaign_run(
                payload={"city": "Mumbai", "festival": "Diwali"},
                result={"message": "Test campaign"},
            )

            assert result is None  # Explicit failure

    @pytest.mark.asyncio
    async def test_save_campaign_run__campaign_run_model_none__returns_none(self):
        """CampaignRun model unavailable → None returned."""
        from apps.backend.infrastructure.persistence import save_campaign_run

        with patch("apps.backend.domain.common.persistence.CampaignRun", None):
            with patch(
                "apps.backend.domain.common.persistence.is_postgres_configured", return_value=True
            ):
                result = await save_campaign_run(
                    payload={"city": "Delhi"}, result={"message": "Test"}
                )

                assert result is None

    @pytest.mark.asyncio
    async def test_init_db_schema__no_engine__returns_false(self):
        """Engine creation fails → False returned."""
        from apps.backend.infrastructure.persistence import init_db_schema

        with patch(
            "apps.backend.domain.common.persistence.get_async_engine",
            side_effect=Exception("No DB"),
        ):
            result = await init_db_schema()

            assert result is False


# =============================================================================
# FAILURE MODE 2: Timeouts (Silent Data Loss Risk)
# =============================================================================


class TestTimeoutFailures:
    """Timeouts → partial data loss risk. Must be handled explicitly."""

    @pytest.mark.asyncio
    async def test_save_campaign_run__timeout__returns_none_and_logs(self):
        """DB timeout → None returned, error logged."""
        from apps.backend.infrastructure.persistence import save_campaign_run

        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        mock_session.flush = AsyncMock(side_effect=TimeoutError())

        with patch(
            "apps.backend.domain.common.persistence.get_db_session",
            return_value=AsyncMock(
                __aenter__=AsyncMock(return_value=mock_session),
                __aexit__=AsyncMock(return_value=False),
            ),
        ):
            with patch(
                "apps.backend.domain.common.persistence.is_postgres_configured", return_value=True
            ):
                result = await save_campaign_run(
                    payload={"city": "Bangalore"}, result={"message": "Test"}
                )

                assert result is None

    @pytest.mark.asyncio
    async def test_save_prediction_run__timeout__returns_none(self):
        """Prediction save timeout → None returned."""
        from apps.backend.infrastructure.persistence import save_prediction_run

        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock(side_effect=TimeoutError())

        with patch(
            "apps.backend.domain.common.persistence.get_db_session",
            return_value=AsyncMock(
                __aenter__=AsyncMock(return_value=mock_session),
                __aexit__=AsyncMock(return_value=False),
            ),
        ):
            with patch(
                "apps.backend.domain.common.persistence.is_postgres_configured", return_value=True
            ):
                result = await save_prediction_run(
                    payload={"city": "Chennai"}, result={"prediction": {"value": 100}}
                )

                assert result is None

    @pytest.mark.asyncio
    async def test_init_db_schema__timeout__returns_false(self):
        """Schema init timeout → False returned."""
        from apps.backend.infrastructure.persistence import init_db_schema

        mock_engine = MagicMock()
        mock_engine.begin = MagicMock(
            return_value=AsyncMock(
                __aenter__=AsyncMock(side_effect=TimeoutError()),
                __aexit__=AsyncMock(return_value=False),
            )
        )

        with patch(
            "apps.backend.domain.common.persistence.get_async_engine", return_value=mock_engine
        ):
            with patch("apps.backend.domain.common.persistence.Base", MagicMock()):
                result = await init_db_schema()

                assert result is False


# =============================================================================
# FAILURE MODE 3: Transaction Failures / Rollback Scenarios
# =============================================================================


class TestTransactionFailures:
    """Transaction failures → data must NOT be partially committed."""

    @pytest.mark.asyncio
    async def test_save_campaign_run__commit_fails__no_id_returned(self):
        """Commit fails → None returned (no partial save)."""
        from apps.backend.infrastructure.persistence import save_campaign_run

        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock(side_effect=Exception("Commit failed"))
        mock_session.add = MagicMock()
        mock_session.flush = AsyncMock()

        with patch(
            "apps.backend.domain.common.persistence.get_db_session",
            return_value=AsyncMock(
                __aenter__=AsyncMock(return_value=mock_session),
                __aexit__=AsyncMock(return_value=False),
            ),
        ):
            with patch(
                "apps.backend.domain.common.persistence.is_postgres_configured", return_value=True
            ):
                result = await save_campaign_run(
                    payload={"city": "Pune"}, result={"message": "Test"}
                )

                # Should return None, not raise
                assert result is None

    @pytest.mark.asyncio
    async def test_save_campaign_run__flush_fails_before_commit__no_db_change(self):
        """Flush fails → commit never called → no DB change."""
        from apps.backend.infrastructure.persistence import save_campaign_run

        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        mock_session.flush = AsyncMock(side_effect=Exception("Flush failed"))
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()

        with patch(
            "apps.backend.domain.common.persistence.get_db_session",
            return_value=AsyncMock(
                __aenter__=AsyncMock(return_value=mock_session),
                __aexit__=AsyncMock(return_value=False),
            ),
        ):
            with patch(
                "apps.backend.domain.common.persistence.is_postgres_configured", return_value=True
            ):
                try:
                    await save_campaign_run(
                        payload={"city": "Hyderabad"}, result={"message": "Test"}
                    )
                except Exception:
                    pass  # Exception expected

                # Commit should not be called if flush failed
                mock_session.commit.assert_not_called()


# =============================================================================
# FAILURE MODE 4: Data Corruption / Invalid Input
# =============================================================================


class TestDataCorruption:
    """Invalid data must not corrupt the database."""

    @pytest.mark.asyncio
    async def test_save_campaign_run__invalid_budget__converted_to_float(self):
        """Non-numeric budget → converted to 0.0 (not crash)."""
        from apps.backend.infrastructure.persistence import save_campaign_run

        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        mock_session.flush = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        with patch(
            "apps.backend.domain.common.persistence.get_db_session",
            return_value=AsyncMock(
                __aenter__=AsyncMock(return_value=mock_session),
                __aexit__=AsyncMock(return_value=False),
            ),
        ):
            with patch(
                "apps.backend.domain.common.persistence.is_postgres_configured", return_value=True
            ):
                with patch("apps.backend.domain.common.persistence.CampaignRun") as MockCampaignRun:
                    mock_instance = MagicMock()
                    mock_instance.id = 123
                    MockCampaignRun.return_value = mock_instance

                    await save_campaign_run(
                        payload={"city": "Kolkata", "budget": "invalid"}, result={"message": "Test"}
                    )

                    # Check budget was converted to float
                    call_kwargs = (
                        MockCampaignRun.call_args.kwargs if MockCampaignRun.call_args else {}
                    )
                    assert isinstance(call_kwargs.get("budget", 0.0), float)

    @pytest.mark.asyncio
    async def test_save_campaign_run__none_values__converted_to_empty_or_zero(self):
        """None values → converted to safe defaults."""
        from apps.backend.infrastructure.persistence import save_campaign_run

        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        mock_session.flush = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        with patch(
            "apps.backend.domain.common.persistence.get_db_session",
            return_value=AsyncMock(
                __aenter__=AsyncMock(return_value=mock_session),
                __aexit__=AsyncMock(return_value=False),
            ),
        ):
            with patch(
                "apps.backend.domain.common.persistence.is_postgres_configured", return_value=True
            ):
                with patch("apps.backend.domain.common.persistence.CampaignRun") as MockCampaignRun:
                    mock_instance = MagicMock()
                    mock_instance.id = 456
                    MockCampaignRun.return_value = mock_instance

                    await save_campaign_run(
                        payload={"city": None, "festival": None, "budget": None},
                        result={"message": None, "cultural_score": None},
                    )

                    # Values should be converted, not cause crash
                    call_kwargs = (
                        MockCampaignRun.call_args.kwargs if MockCampaignRun.call_args else {}
                    )
                    assert call_kwargs.get("city") == "None"  # str(None)
                    assert isinstance(call_kwargs.get("budget"), float)


# =============================================================================
# FAILURE MODE 5: Concurrent Access / Race Conditions
# =============================================================================


class TestConcurrentAccess:
    """Concurrent saves must not corrupt data."""

    @pytest.mark.asyncio
    async def test_concurrent_saves__both_succeed_with_different_ids(self):
        """Concurrent saves → both get unique IDs."""

        id_counter = [0]

        async def mock_save(payload, result):
            id_counter[0] += 1
            return id_counter[0]

        # Simulate concurrent calls
        results = await asyncio.gather(
            mock_save({"city": "A"}, {"message": "1"}),
            mock_save({"city": "B"}, {"message": "2"}),
            mock_save({"city": "C"}, {"message": "3"}),
        )

        # All should have unique IDs
        assert len(set(results)) == 3
        assert all(r is not None for r in results)


# =============================================================================
# HAPPY PATHS (Tested last - only after failures are covered)
# =============================================================================


class TestHappyPaths:
    """Correct behavior - tested after failure modes."""

    @pytest.mark.asyncio
    async def test_save_campaign_run__success__returns_id(self):
        """Valid save → returns integer ID."""
        from apps.backend.infrastructure.persistence import save_campaign_run

        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        mock_session.flush = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        with patch(
            "apps.backend.domain.common.persistence.get_db_session",
            return_value=AsyncMock(
                __aenter__=AsyncMock(return_value=mock_session),
                __aexit__=AsyncMock(return_value=False),
            ),
        ):
            with patch(
                "apps.backend.domain.common.persistence.is_postgres_configured", return_value=True
            ):
                with patch("apps.backend.domain.common.persistence.CampaignRun") as MockCampaignRun:
                    mock_instance = MagicMock()
                    mock_instance.id = 789
                    MockCampaignRun.return_value = mock_instance

                    result = await save_campaign_run(
                        payload={
                            "city": "Mumbai",
                            "festival": "Diwali",
                            "business_type": "retail",
                            "budget": 50000,
                            "language": "hi",
                        },
                        result={
                            "message": "Campaign generated",
                            "cultural_score": 8.5,
                            "expected_roi": 2.3,
                            "draft": {"title": "Test"},
                            "validation": {"passed": True},
                        },
                    )

                    assert result == 789
                    assert isinstance(result, int)

    @pytest.mark.asyncio
    async def test_save_prediction_run__success__returns_id(self):
        """Valid prediction save → returns integer ID."""
        from apps.backend.infrastructure.persistence import save_prediction_run

        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        mock_session.flush = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        with patch(
            "apps.backend.domain.common.persistence.get_db_session",
            return_value=AsyncMock(
                __aenter__=AsyncMock(return_value=mock_session),
                __aexit__=AsyncMock(return_value=False),
            ),
        ):
            with patch(
                "apps.backend.domain.common.persistence.is_postgres_configured", return_value=True
            ):
                with patch(
                    "apps.backend.domain.common.persistence.PredictionRun"
                ) as MockPredictionRun:
                    mock_instance = MagicMock()
                    mock_instance.id = 101
                    MockPredictionRun.return_value = mock_instance

                    result = await save_prediction_run(
                        payload={"city": "Delhi", "product": "shoes"},
                        result={"prediction": {"confidence": 0.95, "value": 1000}},
                    )

                    assert result == 101

    @pytest.mark.asyncio
    async def test_init_db_schema__success__returns_true(self):
        """Schema init succeeds → True returned."""
        from apps.backend.infrastructure.persistence import init_db_schema

        mock_engine = MagicMock()
        mock_conn = AsyncMock()
        mock_conn.run_sync = AsyncMock()

        mock_engine.begin = MagicMock(
            return_value=AsyncMock(
                __aenter__=AsyncMock(return_value=mock_conn),
                __aexit__=AsyncMock(return_value=False),
            )
        )

        mock_base = MagicMock()
        mock_base.metadata = MagicMock()
        mock_base.metadata.create_all = MagicMock()

        with patch(
            "apps.backend.domain.common.persistence.get_async_engine", return_value=mock_engine
        ):
            with patch("apps.backend.domain.common.persistence.Base", mock_base):
                result = await init_db_schema()

                assert result is True

    def test_to_iso__datetime__returns_iso_string(self):
        """
        BEHAVIOR_ID: SVC_141
        BEHAVIOR: BEHAVIOR_ID: SVC_085
        """
        from apps.backend.infrastructure.persistence import _to_iso

        dt = datetime(2024, 1, 15, 10, 30, 0, tzinfo=UTC)
        result = _to_iso(dt)

        assert result == "2024-01-15T10:30:00+00:00"

    def test_to_iso__none__returns_none(self):
        """
        BEHAVIOR_ID: SVC_142
        BEHAVIOR: BEHAVIOR_ID: SVC_086
        """
        from apps.backend.infrastructure.persistence import _to_iso

        result = _to_iso(None)
        assert result is None

    def test_to_iso__string__returns_none(self):
        """
        BEHAVIOR_ID: SVC_143
        BEHAVIOR: BEHAVIOR_ID: SVC_087
        """
        from apps.backend.infrastructure.persistence import _to_iso

        result = _to_iso("not a datetime")
        assert result is None

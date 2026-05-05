"""Risk-based comprehensive tests for Persistence Layer.

Risk Score: 0.88 (Data integrity - silent corruption risk)
Focus: Schema init, campaign/prediction persistence, timeout handling, error recovery
"""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from apps.backend.infrastructure.persistence import (
    DB_TIMEOUT,
    _to_iso,
    init_db_schema,
    save_campaign_run,
    save_prediction_run,
)

# ============================================================================
# A. TIMEOUT CONSTANTS
# ============================================================================


class TestTimeoutConstants:
    """CRITICAL: Timeout must be set appropriately."""

    def test_db_timeout_value(self):
        """
        BEHAVIOR_ID: PERS_001
        BEHAVIOR: DB timeout must be 10 seconds.
        """
        assert DB_TIMEOUT == 10


# ============================================================================
# B. UTILITY FUNCTIONS
# ============================================================================


class TestUtilityFunctions:
    """HIGH: Utility functions must work correctly."""

    def test_to_iso_converts_datetime(self):
        """
        BEHAVIOR_ID: PERS_002
        BEHAVIOR: Must convert datetime to ISO format.
        """
        dt = datetime(2026, 1, 15, 10, 30, 0, tzinfo=UTC)
        result = _to_iso(dt)
        assert result == "2026-01-15T10:30:00+00:00"

    def test_to_iso_returns_none_for_non_datetime(self):
        """
        BEHAVIOR_ID: PERS_003
        BEHAVIOR: Must return None for non-datetime values.
        """
        assert _to_iso("string") is None
        assert _to_iso(123) is None
        assert _to_iso(None) is None


# ============================================================================
# C. SCHEMA INITIALIZATION (CRITICAL)
# ============================================================================


class TestSchemaInitialization:
    """CRITICAL: Schema init must handle failures gracefully."""

    @pytest.mark.asyncio
    async def test_init_schema_success(self):
        """
        BEHAVIOR_ID: PERS_004
        BEHAVIOR: Must initialize schema successfully.
        """
        mock_engine = AsyncMock()
        mock_conn = AsyncMock()
        mock_engine.begin.return_value = MagicMock()
        mock_engine.begin.return_value.__aenter__ = AsyncMock(return_value=mock_conn)
        mock_engine.begin.return_value.__aexit__ = AsyncMock(return_value=False)
        mock_engine.begin.side_effect = None  # Ensure it's not a coroutine
        mock_engine.url = "postgresql://test"

        with patch(
            "apps.backend.domain.common.persistence.get_async_engine", return_value=mock_engine
        ):
            with patch("apps.backend.domain.common.persistence.Base") as mock_base:
                result = await init_db_schema()
                assert result is True

    @pytest.mark.asyncio
    async def test_init_schema_handles_no_engine(self):
        """
        BEHAVIOR_ID: PERS_005
        BEHAVIOR: Must handle missing engine gracefully.
        """
        with patch(
            "apps.backend.domain.common.persistence.get_async_engine",
            side_effect=Exception("No engine"),
        ):
            result = await init_db_schema()
            assert result is False

    @pytest.mark.asyncio
    async def test_init_schema_handles_timeout(self):
        """
        BEHAVIOR_ID: PERS_006
        BEHAVIOR: Must handle timeout gracefully.
        """
        mock_engine = AsyncMock()
        mock_conn = AsyncMock()
        mock_conn.run_sync.side_effect = TimeoutError()
        mock_engine.begin.return_value = MagicMock()
        mock_engine.begin.return_value.__aenter__ = AsyncMock(return_value=mock_conn)
        mock_engine.begin.return_value.__aexit__ = AsyncMock(return_value=False)
        mock_engine.begin.side_effect = None

        with patch(
            "apps.backend.domain.common.persistence.get_async_engine", return_value=mock_engine
        ):
            result = await init_db_schema()
            assert result is False

    @pytest.mark.asyncio
    async def test_init_schema_handles_exception(self):
        """
        BEHAVIOR_ID: PERS_007
        BEHAVIOR: Must handle general exceptions.
        """
        mock_engine = AsyncMock()
        mock_conn = AsyncMock()
        mock_conn.run_sync.side_effect = Exception("DB error")
        mock_engine.begin.return_value = MagicMock()
        mock_engine.begin.return_value.__aenter__ = AsyncMock(return_value=mock_conn)
        mock_engine.begin.return_value.__aexit__ = AsyncMock(return_value=False)
        mock_engine.begin.side_effect = None

        with patch(
            "apps.backend.domain.common.persistence.get_async_engine", return_value=mock_engine
        ):
            result = await init_db_schema()
            assert result is False


# ============================================================================
# D. CAMPAIGN RUN PERSISTENCE (CRITICAL)
# ============================================================================


class TestCampaignRunPersistence:
    """CRITICAL: Campaign runs must be persisted correctly."""

    @pytest.mark.asyncio
    async def test_save_campaign_run_success(self):
        """
        BEHAVIOR_ID: PERS_008
        BEHAVIOR: Must save campaign run successfully.
        """
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()
        mock_session.flush = AsyncMock()
        mock_session.refresh = AsyncMock()

        with patch(
            "apps.backend.domain.common.persistence.get_db_session", return_value=mock_session
        ):
            with patch(
                "apps.backend.domain.common.persistence.is_postgres_configured", return_value=True
            ):
                with patch(
                    "apps.backend.domain.common.persistence.CampaignRun"
                ) as mock_campaign_run:
                    mock_instance = MagicMock()
                    mock_instance.id = 123
                    mock_campaign_run.return_value = mock_instance

                    payload = {"campaign_name": "Test Campaign"}
                    result_data = {"status": "success", "metrics": {"clicks": 100}}

                    result = await save_campaign_run(payload=payload, result=result_data)

                    assert result == 123
                    mock_session.add.assert_called_once()
                    mock_session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_save_campaign_run_handles_db_not_configured(self):
        """
        BEHAVIOR_ID: PERS_009
        BEHAVIOR: Must handle unconfigured DB gracefully.
        """
        with patch(
            "apps.backend.domain.common.persistence.is_postgres_configured", return_value=False
        ):
            payload = {"campaign_name": "Test"}
            result_data = {"status": "success"}

            result = await save_campaign_run(payload=payload, result=result_data)

            assert result is None

    @pytest.mark.asyncio
    async def test_save_campaign_run_handles_exception(self):
        """
        BEHAVIOR_ID: PERS_010
        BEHAVIOR: Must handle persistence exceptions.
        """
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()
        mock_session.flush = AsyncMock()
        mock_session.refresh = AsyncMock()
        mock_session.commit.side_effect = Exception("DB error")

        with patch(
            "apps.backend.domain.common.persistence.get_db_session", return_value=mock_session
        ):
            with patch(
                "apps.backend.domain.common.persistence.is_postgres_configured", return_value=True
            ):
                with patch("apps.backend.domain.common.persistence.CampaignRun"):
                    payload = {"campaign_name": "Test"}
                    result_data = {"status": "success"}

                    result = await save_campaign_run(payload=payload, result=result_data)

                    assert result is None

    @pytest.mark.asyncio
    async def test_save_campaign_run_with_timestamp(self):
        """
        BEHAVIOR_ID: PERS_011
        BEHAVIOR: Must handle timestamp fields.
        """
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()
        mock_session.flush = AsyncMock()
        mock_session.refresh = AsyncMock()

        with patch(
            "apps.backend.domain.common.persistence.get_db_session", return_value=mock_session
        ):
            with patch(
                "apps.backend.domain.common.persistence.is_postgres_configured", return_value=True
            ):
                with patch(
                    "apps.backend.domain.common.persistence.CampaignRun"
                ) as mock_campaign_run:
                    mock_instance = MagicMock()
                    mock_instance.id = 456
                    mock_campaign_run.return_value = mock_instance

                    payload = {
                        "campaign_name": "Test",
                        "created_at": datetime.now(UTC),
                    }
                    result_data = {"completed_at": datetime.now(UTC)}

                    result = await save_campaign_run(payload=payload, result=result_data)

                    assert result == 456


# ============================================================================
# E. PREDICTION RUN PERSISTENCE (CRITICAL)
# ============================================================================


class TestPredictionRunPersistence:
    """CRITICAL: Prediction runs must be persisted correctly."""

    @pytest.mark.asyncio
    async def test_save_prediction_run_success(self):
        """
        BEHAVIOR_ID: PERS_012
        BEHAVIOR: Must save prediction run successfully.
        """
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()
        mock_session.flush = AsyncMock()
        mock_session.refresh = AsyncMock()

        with patch(
            "apps.backend.domain.common.persistence.get_db_session", return_value=mock_session
        ):
            with patch(
                "apps.backend.domain.common.persistence.is_postgres_configured", return_value=True
            ):
                with patch(
                    "apps.backend.domain.common.persistence.PredictionRun"
                ) as mock_prediction_run:
                    mock_instance = MagicMock()
                    mock_instance.id = 789
                    mock_prediction_run.return_value = mock_instance

                    city = "mumbai"
                    festival = "diwali"
                    prediction_value = 1500.0
                    confidence = 0.85

                    result = await save_prediction_run(
                        payload={"city": city, "festival": festival},
                        result={
                            "prediction": {
                                "expected_uplift_percent": prediction_value,
                                "confidence": confidence,
                            }
                        },
                    )

                    assert result == 789
                    mock_session.add.assert_called_once()
                    mock_session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_save_prediction_run_handles_db_not_configured(
        self, campaign_payload_festival_diwali
    ):
        """
        BEHAVIOR_ID: PERS_013
        BEHAVIOR: Must handle unconfigured DB gracefully.
        """
        with patch(
            "apps.backend.domain.common.persistence.is_postgres_configured", return_value=False
        ):
            result = await save_prediction_run(
                payload=campaign_payload_festival_diwali,
                result={"prediction": {"expected_uplift_percent": 1000.0, "confidence": 0.8}},
            )

            assert result is None

    @pytest.mark.asyncio
    async def test_save_prediction_run_handles_exception(self, campaign_payload_festival_diwali):
        """
        BEHAVIOR_ID: PERS_014
        BEHAVIOR: Must handle persistence exceptions.
        """
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()
        mock_session.flush = AsyncMock()
        mock_session.refresh = AsyncMock()
        mock_session.commit.side_effect = Exception("DB error")

        with patch(
            "apps.backend.domain.common.persistence.get_db_session", return_value=mock_session
        ):
            with patch(
                "apps.backend.domain.common.persistence.is_postgres_configured", return_value=True
            ):
                with patch("apps.backend.domain.common.persistence.PredictionRun"):
                    result = await save_prediction_run(
                        payload=campaign_payload_festival_diwali,
                        result={
                            "prediction": {"expected_uplift_percent": 1000.0, "confidence": 0.8}
                        },
                    )

                    assert result is None


# ============================================================================
# F. TIMEOUT HANDLING
# ============================================================================


class TestTimeoutHandling:
    """HIGH: Must handle operation timeouts."""

    @pytest.mark.asyncio
    async def test_uses_asyncio_timeout(self):
        """
        BEHAVIOR_ID: PERS_015
        BEHAVIOR: Must use asyncio.timeout for operations.
        """
        mock_engine = AsyncMock()
        mock_conn = AsyncMock()
        mock_engine.begin.return_value = MagicMock()
        mock_engine.begin.return_value.__aenter__ = AsyncMock(return_value=mock_conn)
        mock_engine.begin.return_value.__aexit__ = AsyncMock(return_value=False)
        mock_engine.begin.side_effect = None
        mock_engine.url = "postgresql://test"

        with patch(
            "apps.backend.domain.common.persistence.get_async_engine", return_value=mock_engine
        ):
            with patch("apps.backend.domain.common.persistence.asyncio.timeout") as mock_timeout:
                mock_timeout.return_value.__aenter__ = AsyncMock()
                mock_timeout.return_value.__aexit__ = AsyncMock(return_value=False)

                await init_db_schema()

                mock_timeout.assert_called_with(DB_TIMEOUT)


# ============================================================================
# G. EDGE CASES
# ============================================================================


class TestEdgeCases:
    """HIGH: Must handle edge cases."""

    @pytest.mark.asyncio
    async def test_save_campaign_run_with_empty_payload(self):
        """
        BEHAVIOR_ID: PERS_016
        BEHAVIOR: Must handle empty payload.
        """
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()
        mock_session.flush = AsyncMock()
        mock_session.refresh = AsyncMock()

        with patch(
            "apps.backend.domain.common.persistence.get_db_session", return_value=mock_session
        ):
            with patch(
                "apps.backend.domain.common.persistence.is_postgres_configured", return_value=True
            ):
                with patch(
                    "apps.backend.domain.common.persistence.CampaignRun"
                ) as mock_campaign_run:
                    mock_instance = MagicMock()
                    mock_instance.id = 1
                    mock_campaign_run.return_value = mock_instance

                    result = await save_campaign_run(payload={}, result={})

                    assert result == 1

    @pytest.mark.asyncio
    async def test_save_prediction_run_with_zero_values(self):
        """
        BEHAVIOR_ID: PERS_017
        BEHAVIOR: Must handle zero prediction values.
        """
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()
        mock_session.flush = AsyncMock()
        mock_session.refresh = AsyncMock()

        with patch(
            "apps.backend.domain.common.persistence.get_db_session", return_value=mock_session
        ):
            with patch(
                "apps.backend.domain.common.persistence.is_postgres_configured", return_value=True
            ):
                with patch(
                    "apps.backend.domain.common.persistence.PredictionRun"
                ) as mock_prediction_run:
                    mock_instance = MagicMock()
                    mock_instance.id = 1
                    mock_prediction_run.return_value = mock_instance

                    result = await save_prediction_run(
                        payload={"city": "mumbai", "festival": "diwali"},
                        result={"prediction": {"expected_uplift_percent": 0.0, "confidence": 0.0}},
                    )

                    assert result == 1


# ============================================================================
# H. CONTRACT TESTS
# ============================================================================


class TestContractCompliance:
    """API contract stability."""

    @pytest.mark.asyncio
    async def test_save_campaign_run_returns_optional_int(self):
        """
        BEHAVIOR_ID: PERS_018
        BEHAVIOR: save_campaign_run must return Optional[int].
        """
        with patch(
            "apps.backend.domain.common.persistence.is_postgres_configured", return_value=False
        ):
            result = await save_campaign_run(payload={}, result={})

            assert result is None

    @pytest.mark.asyncio
    async def test_save_prediction_run_returns_optional_int(self):
        """
        BEHAVIOR_ID: PERS_019
        BEHAVIOR: save_prediction_run must return Optional[int].
        """
        with patch(
            "apps.backend.domain.common.persistence.is_postgres_configured", return_value=False
        ):
            result = await save_prediction_run(
                payload={"city": "mumbai", "festival": "diwali"},
                result={"prediction": {"expected_uplift_percent": 100.0, "confidence": 0.8}},
            )

            assert result is None

    @pytest.mark.asyncio
    async def test_init_db_schema_returns_bool(self):
        """
        BEHAVIOR_ID: PERS_020
        BEHAVIOR: init_db_schema must return bool.
        """
        with patch(
            "apps.backend.domain.common.persistence.get_async_engine",
            side_effect=Exception("No engine"),
        ):
            result = await init_db_schema()

            assert isinstance(result, bool)

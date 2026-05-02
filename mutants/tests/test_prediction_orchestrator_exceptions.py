"""
Day 4: Exception handling tests for prediction_orchestrator.py
Target: 17% → 90% coverage
Tests for exception paths in orchestrate_festival_prediction and batch_predict_festivals
"""

import pytest
from unittest.mock import AsyncMock, patch

from backend.services.prediction_orchestrator import (
    orchestrate_festival_prediction,
    get_upcoming_festivals_for_city,
    batch_predict_festivals,
    PredictionValidationError,
    PredictionServiceError,
)


class TestOrchestrateFestivalPredictionExceptions:
    """Test exception handling in orchestrate_festival_prediction - covers lines 66-67, 84-86, 100-101, 114-115"""

    @pytest.mark.asyncio
    async def test_validation_exception_wrapping(self):
        """Test lines 66-67: Validation error is wrapped in PredictionValidationError."""
        with patch(
            "backend.services.prediction_orchestrator.validators.validate_city"
        ) as mock_validate:
            mock_validate.side_effect = ValueError("Invalid city name")

            with pytest.raises(PredictionValidationError) as exc_info:
                await orchestrate_festival_prediction(
                    city="invalid_city",
                    festival="diwali",
                    business_type="retail",
                    historical_avg_daily_sales=50000.0,
                )

            assert "Input validation failed" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_prediction_service_exception(self):
        """Test lines 84-86: Prediction failure is wrapped in PredictionServiceError."""
        with patch(
            "backend.services.prediction_orchestrator.validators.validate_city",
            return_value="mumbai",
        ):
            with patch(
                "backend.services.prediction_orchestrator.validators.validate_festival"
            ):
                with patch(
                    "backend.services.prediction_orchestrator.validators.validate_business_type",
                    return_value="retail",
                ):
                    with patch(
                        "backend.services.prediction_orchestrator.prediction_service.predict_festival_sales"
                    ) as mock_predict:
                        mock_predict.side_effect = Exception(
                            "Prediction engine failure"
                        )

                        with pytest.raises(PredictionServiceError) as exc_info:
                            await orchestrate_festival_prediction(
                                city="mumbai",
                                festival="diwali",
                                business_type="retail",
                                historical_avg_daily_sales=50000.0,
                            )

                        assert "Prediction failed" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_analytics_recording_exception_logged(self):
        """Test lines 100-101: Analytics recording failure is logged but not raised."""
        with patch(
            "backend.services.prediction_orchestrator.validators.validate_city",
            return_value="mumbai",
        ):
            with patch(
                "backend.services.prediction_orchestrator.validators.validate_festival"
            ):
                with patch(
                    "backend.services.prediction_orchestrator.validators.validate_business_type",
                    return_value="retail",
                ):
                    with patch(
                        "backend.services.prediction_orchestrator.prediction_service.predict_festival_sales",
                        new_callable=AsyncMock,
                    ) as mock_predict:
                        mock_predict.return_value = {
                            "prediction": {"expected_uplift_percent": 25.0},
                            "confidence": 0.85,
                        }
                        with patch(
                            "backend.services.analytics_store.record_prediction"
                        ) as mock_record:
                            mock_record.side_effect = Exception(
                                "Analytics store unavailable"
                            )

                            # Should not raise exception, just log
                            result = await orchestrate_festival_prediction(
                                city="mumbai",
                                festival="diwali",
                                business_type="retail",
                                historical_avg_daily_sales=50000.0,
                            )

                            # Should still return result
                            assert result is not None
                            assert (
                                result["prediction"]["expected_uplift_percent"] == 25.0
                            )

    @pytest.mark.asyncio
    async def test_persistence_exception_logged(self):
        """Test lines 114-115: Persistence failure is logged but not raised."""
        with patch(
            "backend.services.prediction_orchestrator.validators.validate_city",
            return_value="mumbai",
        ):
            with patch(
                "backend.services.prediction_orchestrator.validators.validate_festival"
            ):
                with patch(
                    "backend.services.prediction_orchestrator.validators.validate_business_type",
                    return_value="retail",
                ):
                    with patch(
                        "backend.services.prediction_orchestrator.prediction_service.predict_festival_sales",
                        new_callable=AsyncMock,
                    ) as mock_predict:
                        mock_predict.return_value = {
                            "prediction": {"expected_uplift_percent": 25.0},
                            "confidence": 0.85,
                        }
                        with patch(
                            "backend.services.analytics_store.record_prediction"
                        ):
                            with patch(
                                "backend.services.persistence.save_prediction_run"
                            ) as mock_save:
                                mock_save.side_effect = Exception(
                                    "Database unavailable"
                                )

                                # Should not raise exception, just log
                                result = await orchestrate_festival_prediction(
                                    city="mumbai",
                                    festival="diwali",
                                    business_type="retail",
                                    historical_avg_daily_sales=50000.0,
                                )

                                # Should still return result
                                assert result is not None

    @pytest.mark.asyncio
    async def test_negative_sales_validation(self):
        """Test line 71-73: Validation fails for non-positive historical sales."""
        with patch(
            "backend.services.prediction_orchestrator.validators.validate_city",
            return_value="mumbai",
        ):
            with patch(
                "backend.services.prediction_orchestrator.validators.validate_festival"
            ):
                with patch(
                    "backend.services.prediction_orchestrator.validators.validate_business_type",
                    return_value="retail",
                ):
                    with pytest.raises(PredictionValidationError) as exc_info:
                        await orchestrate_festival_prediction(
                            city="mumbai",
                            festival="diwali",
                            business_type="retail",
                            historical_avg_daily_sales=-100.0,  # Negative value
                        )

                    assert "must be positive" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_analytics_exception_non_dict_result(self):
        """Test line 89-91: Handle non-dict prediction result gracefully."""
        with patch(
            "backend.services.prediction_orchestrator.validators.validate_city",
            return_value="mumbai",
        ):
            with patch(
                "backend.services.prediction_orchestrator.validators.validate_festival"
            ):
                with patch(
                    "backend.services.prediction_orchestrator.validators.validate_business_type",
                    return_value="retail",
                ):
                    with patch(
                        "backend.services.prediction_orchestrator.prediction_service.predict_festival_sales",
                        new_callable=AsyncMock,
                    ) as mock_predict:
                        # Return non-dict result
                        mock_predict.return_value = "invalid_result"

                        # Should not raise when trying to record analytics
                        result = await orchestrate_festival_prediction(
                            city="mumbai",
                            festival="diwali",
                            business_type="retail",
                            historical_avg_daily_sales=50000.0,
                        )

                        assert result == "invalid_result"


class TestBatchPredictFestivalsExceptions:
    """Test exception handling in batch_predict_festivals - covers lines 199-201"""

    @pytest.mark.asyncio
    async def test_batch_prediction_some_failures(self):
        """Test lines 199-201: Some cities fail, errors collected."""
        with patch(
            "backend.services.prediction_orchestrator.validators.validate_city"
        ) as mock_validate:
            # First call succeeds, second fails
            mock_validate.side_effect = ["mumbai", Exception("Invalid city")]

            with patch(
                "backend.services.prediction_orchestrator.orchestrate_festival_prediction",
                new_callable=AsyncMock,
            ) as mock_orchestrate:
                mock_orchestrate.return_value = {
                    "prediction": {"expected_uplift_percent": 25.0},
                    "confidence": 0.85,
                }

                result = await batch_predict_festivals(
                    cities=["Mumbai", "InvalidCity"],
                    festival="diwali",
                )

                assert len(result["predictions"]) >= 1
                assert result["errors"] is not None
                assert len(result["errors"]) >= 1

    @pytest.mark.asyncio
    async def test_batch_prediction_all_fail(self):
        """Test batch_predict when all cities fail."""
        with patch(
            "backend.services.prediction_orchestrator.validators.validate_city"
        ) as mock_validate:
            mock_validate.side_effect = Exception("All invalid")

            with patch(
                "backend.services.prediction_orchestrator.logger"
            ) as mock_logger:
                result = await batch_predict_festivals(
                    cities=["City1", "City2"],
                    festival="diwali",
                )

                assert len(result["predictions"]) == 0
                assert len(result["errors"]) == 2
                assert result["errors"] is not None


class TestGetUpcomingFestivalsSuccess:
    """Test successful paths in get_upcoming_festivals_for_city"""

    def test_get_upcoming_festivals_success(self):
        """Test successful festival retrieval."""
        with patch("backend.services.config_loader.load_festivals") as mock_load:
            mock_load.return_value = {
                "diwali": {
                    "commercial_impact_score": 5,
                    "peak_categories": ["electronics"],
                },
                "holi": {"commercial_impact_score": 4, "peak_categories": ["colors"]},
            }

            with patch(
                "config.settings.CITY_CONFIG",
                {"mumbai": {"key_festivals": ["diwali", "holi"]}},
            ):
                result = get_upcoming_festivals_for_city("Mumbai", limit=5)

                assert result["city"] == "mumbai"
                assert len(result["upcoming_festivals"]) == 2
                assert result["total"] == 2
                assert result["upcoming_festivals"][0]["name"] == "Diwali"

    def test_get_upcoming_festivals_empty(self):
        """Test with unknown city - returns empty list."""
        with patch("backend.services.config_loader.load_festivals") as mock_load:
            mock_load.return_value = {}

            with patch("config.settings.CITY_CONFIG", {}):
                result = get_upcoming_festivals_for_city("UnknownCity", limit=5)

                assert result["city"] == "unknowncity"
                assert len(result["upcoming_festivals"]) == 0
                assert result["total"] == 0

    def test_get_upcoming_festivals_respects_limit(self):
        """Test that limit parameter is respected."""
        with patch("backend.services.config_loader.load_festivals") as mock_load:
            mock_load.return_value = {
                "diwali": {"commercial_impact_score": 5, "peak_categories": []},
                "holi": {"commercial_impact_score": 4, "peak_categories": []},
                "eid": {"commercial_impact_score": 3, "peak_categories": []},
            }

            with patch(
                "config.settings.CITY_CONFIG",
                {"mumbai": {"key_festivals": ["diwali", "holi", "eid"]}},
            ):
                result = get_upcoming_festivals_for_city("Mumbai", limit=2)

                assert len(result["upcoming_festivals"]) == 2
                assert result["total"] == 2

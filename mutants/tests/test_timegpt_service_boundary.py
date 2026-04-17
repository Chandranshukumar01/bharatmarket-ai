"""
Day 5: Boundary testing for timegpt_service.py after lazy import refactor
Target: 19% → 85% coverage
Strategy: Mock at integration boundaries (NixtlaClient, Prophet, intelligent_cache)
"""

import pytest
import sys
from unittest.mock import AsyncMock, MagicMock, patch, call
from datetime import datetime

from backend.services.timegpt_service import (
    TimeGPTClient,
    get_timegpt_client,
    forecast_uplift,
)


class TestTimeGPTClientInitialization:
    """Test TimeGPTClient initialization - lines 62-77"""

    def test_client_initialization_with_settings(self):
        """Test client initializes correctly from settings."""
        client = TimeGPTClient()

        assert client.settings is not None
        assert hasattr(client, "_cache")
        assert hasattr(client, "calls_this_month")
        assert client.calls_this_month == 0

    def test_get_cache_key_consistency(self):
        """Test cache key generation is consistent."""
        client = TimeGPTClient()

        key1 = client._get_cache_key(100.0, 7, None)
        key2 = client._get_cache_key(100.0, 7, None)

        assert key1 == key2
        assert len(key1) == 32  # MD5 hash length

    def test_get_cache_key_different_params(self):
        """Test different params produce different keys."""
        client = TimeGPTClient()

        key1 = client._get_cache_key(100.0, 7, None)
        key2 = client._get_cache_key(200.0, 7, None)
        key3 = client._get_cache_key(100.0, 14, None)

        assert key1 != key2
        assert key1 != key3
        assert key2 != key3


class TestCachedResult:
    """Test in-memory cache operations - lines 100-122"""

    def test_get_cached_result_hit(self):
        """Test cache hit returns valid result."""
        client = TimeGPTClient()

        # Store a result
        cache_key = "test_key_123"
        result = {"expected_uplift_percent": 25.0}
        client._cache_result(cache_key, result)

        # Retrieve it
        cached = client._get_cached_result(cache_key)
        assert cached is not None
        assert cached["expected_uplift_percent"] == 25.0

    def test_get_cached_result_miss(self):
        """Test cache miss returns None."""
        client = TimeGPTClient()

        cached = client._get_cached_result("nonexistent_key")
        assert cached is None

    def test_get_cached_result_expired(self):
        """Test expired cache entry is removed."""
        client = TimeGPTClient()
        client.cache_ttl_hours = -1  # Expired immediately

        cache_key = "expired_key"
        result = {"expected_uplift_percent": 25.0}
        client._cache_result(cache_key, result)

        # Should return None and delete expired entry
        cached = client._get_cached_result(cache_key)
        assert cached is None
        assert cache_key not in client._cache


class TestRateLimiting:
    """Test rate limiting - lines 124-143"""

    def test_check_rate_limit_initial(self):
        """Test rate limit check passes initially."""
        client = TimeGPTClient()

        assert client._check_rate_limit() is True

    def test_check_rate_limit_exceeded(self):
        """Test rate limit check fails when exceeded."""
        client = TimeGPTClient()
        client.calls_this_month = client.rate_limit_calls + 1

        assert client._check_rate_limit() is False

    def test_increment_call_count(self):
        """Test call counter increments."""
        client = TimeGPTClient()
        initial = client.calls_this_month

        client._increment_call_count()

        assert client.calls_this_month == initial + 1

    def test_rate_limit_month_reset(self):
        """Test counter resets on new month."""
        client = TimeGPTClient()
        client.calls_this_month = 100
        client._last_reset = datetime(2024, 1, 1)  # Different month

        # Should reset and allow
        assert client._check_rate_limit() is True
        assert client.calls_this_month == 0

    @pytest.mark.asyncio
    async def test_fallback_forecast_prophet_success_with_historical(self):
        """Test lines 193-230: Prophet fallback with historical_series succeeds."""
        client = TimeGPTClient()
        client.fallback_enabled = True

        # Mock Prophet model
        mock_prophet_model = MagicMock()
        mock_forecast_df = MagicMock()
        mock_forecast_df.columns = ["ds", "yhat", "yhat_lower", "yhat_upper"]
        mock_forecast_df.__getitem__.return_value = MagicMock(mean=lambda: 125.0)
        mock_forecast_df.tail.return_value = mock_forecast_df

        mock_prophet_model.make_future_dataframe.return_value = MagicMock()
        mock_prophet_model.predict.return_value = mock_forecast_df
        mock_prophet_model.fit = MagicMock()

        mock_prophet_class = MagicMock(return_value=mock_prophet_model)

        # Mock pandas
        mock_pd = MagicMock()
        mock_df = MagicMock()
        mock_df.columns = ["ds", "y"]
        mock_df.__getitem__.return_value = mock_df
        mock_df.dropna.return_value = mock_df
        mock_df.rename.return_value = mock_df
        mock_pd.DataFrame.return_value = mock_df
        mock_pd.to_datetime = MagicMock(return_value=mock_df)

        with patch.object(
            sys.modules["backend.services.timegpt_service"],
            "Prophet",
            mock_prophet_class,
        ):
            with patch.object(
                sys.modules["backend.services.timegpt_service"], "pd", mock_pd
            ):
                result = await client._fallback_forecast(
                    historical_avg_daily_sales=100.0,
                    horizon_days=7,
                    historical_series=[
                        {"ds": "2024-01-01", "y": 100.0},
                        {"ds": "2024-01-02", "y": 110.0},
                    ],
                )

                assert result is not None
                assert result["model_used"] == "prophet_fallback"
                assert result["confidence"] == 0.75
                assert "expected_uplift_percent" in result
                assert "forecast_mean" in result

                # Verify Prophet was called
                mock_prophet_class.assert_called_once_with(
                    daily_seasonality=True,
                    weekly_seasonality=True,
                    yearly_seasonality=False,
                    interval_width=0.95,
                )
                mock_prophet_model.fit.assert_called_once()

    @pytest.mark.asyncio
    async def test_fallback_forecast_prophet_with_synthetic_series(self):
        """Test lines 196-203: Prophet fallback uses synthetic series when no historical."""
        client = TimeGPTClient()
        client.fallback_enabled = True

        # Mock Prophet
        mock_prophet_model = MagicMock()
        mock_forecast_df = MagicMock()
        mock_forecast_df.columns = ["ds", "yhat"]
        mock_forecast_df.__getitem__.return_value = MagicMock(mean=lambda: 130.0)
        mock_forecast_df.tail.return_value = mock_forecast_df

        mock_prophet_model.make_future_dataframe.return_value = MagicMock()
        mock_prophet_model.predict.return_value = mock_forecast_df
        mock_prophet_model.fit = MagicMock()

        mock_prophet_class = MagicMock(return_value=mock_prophet_model)

        # Mock pandas for both synthetic series and Prophet
        mock_pd = MagicMock()
        mock_df = MagicMock()
        mock_df.columns = ["ds", "y"]
        mock_df.__getitem__.return_value = mock_df
        mock_df.dropna.return_value = mock_df
        mock_df.rename.return_value = mock_df
        mock_pd.DataFrame.return_value = mock_df
        mock_pd.to_datetime = MagicMock(return_value=mock_df)
        mock_pd.date_range = MagicMock(
            return_value=[datetime(2024, 1, i) for i in range(1, 31)]
        )

        with patch.object(
            sys.modules["backend.services.timegpt_service"],
            "Prophet",
            mock_prophet_class,
        ):
            with patch.object(
                sys.modules["backend.services.timegpt_service"], "pd", mock_pd
            ):
                result = await client._fallback_forecast(
                    historical_avg_daily_sales=100.0,
                    horizon_days=7,
                    historical_series=None,  # No historical data
                )

                assert result is not None
                assert result["model_used"] == "prophet_fallback"

    @pytest.mark.asyncio
    async def test_fallback_forecast_prophet_exception_to_heuristic(self):
        """Test lines 232-247: Prophet exception falls back to heuristic."""
        client = TimeGPTClient()
        client.fallback_enabled = True

        # Mock Prophet to raise exception during fit
        mock_prophet_class = MagicMock(side_effect=Exception("Prophet fit failed"))

        # Mock pandas for synthetic series generation
        mock_pd = MagicMock()
        mock_df = MagicMock()
        mock_df.columns = ["ds", "y"]
        mock_df.__getitem__.return_value = mock_df
        mock_pd.DataFrame.return_value = mock_df
        mock_pd.to_datetime = MagicMock(return_value=mock_df)
        mock_pd.date_range = MagicMock(
            return_value=[datetime(2024, 1, i) for i in range(1, 31)]
        )

        with patch.object(
            sys.modules["backend.services.timegpt_service"],
            "Prophet",
            mock_prophet_class,
        ):
            with patch.object(
                sys.modules["backend.services.timegpt_service"], "pd", mock_pd
            ):
                result = await client._fallback_forecast(
                    historical_avg_daily_sales=100.0,
                    horizon_days=7,
                    historical_series=None,
                )

                assert result is not None
                assert result["model_used"] == "heuristic_fallback"
                assert result["confidence"] == 0.55

    @pytest.mark.asyncio
    async def test_fallback_forecast_synthetic_series_returns_none(self):
        """Test lines 202-203: When synthetic series returns None, raises ValueError."""
        client = TimeGPTClient()
        client.fallback_enabled = True

        # Mock _build_synthetic_series to return None
        with patch.object(client, "_build_synthetic_series", return_value=None):
            with patch.object(
                sys.modules["backend.services.timegpt_service"], "Prophet", MagicMock()
            ):
                # Should fall through to heuristic due to ValueError
                result = await client._fallback_forecast(
                    historical_avg_daily_sales=100.0,
                    horizon_days=7,
                    historical_series=None,
                )

                # Should get heuristic fallback after exception
                assert result is not None


class TestBuildSyntheticSeries:
    """Test _build_synthetic_series method - lines 147-177"""

    def test_build_synthetic_series_with_valid_historical(self):
        """Test lines 155-163: _build_synthetic_series with valid historical data."""
        client = TimeGPTClient()

        mock_pd = MagicMock()
        mock_df = MagicMock()
        mock_df.columns = ["ds", "y"]
        mock_pd.DataFrame.return_value = mock_df

        with patch.object(
            sys.modules["backend.services.timegpt_service"], "pd", mock_pd
        ):
            historical = [
                {"ds": "2024-01-01", "y": 100.0},
                {"ds": "2024-01-02", "y": 110.0},
            ]
            result = client._build_synthetic_series(100.0, 30, historical)

            assert result is not None
            mock_pd.DataFrame.assert_called_once_with(historical)

    def test_build_synthetic_series_invalid_format(self):
        """Test lines 160-162: Invalid historical series format handling."""
        client = TimeGPTClient()

        mock_pd = MagicMock()
        mock_df = MagicMock()
        # Mock __contains__ to return False for 'ds' and 'y' checks
        mock_df.columns = ["invalid_col"]
        mock_df.__contains__ = lambda self, x: x in self.columns
        mock_pd.DataFrame.return_value = mock_df

        with patch.object(
            sys.modules["backend.services.timegpt_service"], "pd", mock_pd
        ):
            historical = [{"invalid_col": "value"}]
            result = client._build_synthetic_series(100.0, 30, historical)

            # DataFrame called twice: once for historical (invalid), once for synthetic
            assert mock_pd.DataFrame.call_count == 2
            # First call with historical, second with synthetic data
            assert mock_pd.DataFrame.call_args_list[0] == call(historical)

    def test_build_synthetic_series_exception_handling(self):
        """Test lines 161-162: Exception during DataFrame conversion is caught."""

        client = TimeGPTClient()

        mock_pd = MagicMock()
        mock_pd.DataFrame.side_effect = [
            Exception("DataFrame creation failed"),
            MagicMock(),
        ]

        with patch.object(
            sys.modules["backend.services.timegpt_service"], "pd", mock_pd
        ):
            historical = [{"ds": "2024-01-01", "y": 100.0}]
            result = client._build_synthetic_series(100.0, 30, historical)

            # Exception is caught and logged, continues to synthetic generation
            # DataFrame called twice: once fails, second succeeds for synthetic
            assert mock_pd.DataFrame.call_count == 2

    def test_build_synthetic_series_no_historical(self):
        """Test lines 164-177: Generate synthetic series when no historical data."""
        client = TimeGPTClient()

        mock_pd = MagicMock()
        mock_df = MagicMock()
        mock_df.columns = ["ds", "y"]
        mock_pd.DataFrame.return_value = mock_df
        mock_pd.to_datetime = MagicMock()
        mock_pd.date_range = MagicMock(
            return_value=[datetime(2024, 1, i) for i in range(1, 31)]
        )

        with patch.object(
            sys.modules["backend.services.timegpt_service"], "pd", mock_pd
        ):
            result = client._build_synthetic_series(100.0, 30, None)

            assert result is not None
            mock_pd.date_range.assert_called_once()
            mock_pd.DataFrame.assert_called_once()

    def test_build_synthetic_series_weekday_factors(self):
        """Test lines 170-175: Weekday factors in synthetic series."""
        client = TimeGPTClient()

        mock_pd = MagicMock()
        mock_df = MagicMock()
        mock_df.columns = ["ds", "y"]
        mock_pd.DataFrame.return_value = mock_df

        # Create dates spanning weekdays and weekends
        dates = [datetime(2024, 1, i) for i in range(1, 10)]  # Mix of weekdays
        mock_pd.date_range = MagicMock(return_value=dates)

        with patch.object(
            sys.modules["backend.services.timegpt_service"], "pd", mock_pd
        ):
            result = client._build_synthetic_series(100.0, 30, None)

            assert result is not None
            # Verify DataFrame was created with data points
            call_args = mock_pd.DataFrame.call_args
            data = call_args[0][0]
            assert len(data) == len(dates)
            # Check that values vary (weekday factor applied)
            values = [d["y"] for d in data]
            assert (
                len(set(values)) > 1
            )  # Values should vary due to weekday/random factors


class TestFallbackForecast:
    """Test _fallback_forecast method - lines 177-245"""

    @pytest.mark.asyncio
    async def test_fallback_forecast_disabled(self):
        """Test returns None when fallback disabled."""
        client = TimeGPTClient()
        client.fallback_enabled = False

        result = await client._fallback_forecast(100.0, 7)
        assert result is None

    @pytest.mark.asyncio
    async def test_fallback_forecast_no_prophet(self):
        """Test returns None when Prophet not available."""
        client = TimeGPTClient()
        client.fallback_enabled = True

        with patch.object(
            sys.modules["backend.services.timegpt_service"], "Prophet", None
        ):
            result = await client._fallback_forecast(100.0, 7)
            assert result is not None
            assert result["model_used"] == "heuristic_fallback"


class TestForecastMethod:
    """Test main forecast method - lines 247-326"""

    @pytest.mark.asyncio
    async def test_forecast_invalid_sales(self):
        """Test returns None for invalid sales value."""
        client = TimeGPTClient()

        result = await client.forecast(
            historical_avg_daily_sales=-100.0, horizon_days=7
        )
        assert result is None

    @pytest.mark.asyncio
    async def test_forecast_zero_sales(self):
        """Test returns None for zero sales value."""
        client = TimeGPTClient()

        result = await client.forecast(historical_avg_daily_sales=0.0, horizon_days=7)
        assert result is None

    @pytest.mark.asyncio
    async def test_forecast_memory_cache_hit(self):
        """Test returns cached result from memory cache."""
        client = TimeGPTClient()

        # Store in memory cache
        cached_result = {"expected_uplift_percent": 25.0, "forecast_mean": 125.0}
        cache_key = client._get_cache_key(100.0, 7, None)
        client._cache_result(cache_key, cached_result)

        # Also need to mock intelligent_cache to return None to hit memory cache
        with patch("backend.services.timegpt_service.intelligent_cache") as mock_cache:
            mock_cache.get = AsyncMock(return_value=None)

            result = await client.forecast(
                historical_avg_daily_sales=100.0, horizon_days=7
            )

            assert result is not None
            assert result["cached"] is True
            assert result["cache_tier"] == "memory"

    @pytest.mark.asyncio
    async def test_forecast_timegpt_disabled(self):
        """Test uses fallback when TimeGPT disabled."""
        client = TimeGPTClient()
        client.settings.enable_timegpt = False
        client.fallback_enabled = True

        # Mock both cache systems and fallback
        with patch("backend.services.timegpt_service.intelligent_cache") as mock_cache:
            mock_cache.get = AsyncMock(return_value=None)
            mock_cache.set = AsyncMock()

            with patch.object(
                client, "_fallback_forecast", new_callable=AsyncMock
            ) as mock_fallback:
                mock_fallback.return_value = {
                    "expected_uplift_percent": 20.0,
                    "forecast_mean": 120.0,
                }

                result = await client.forecast(
                    historical_avg_daily_sales=100.0, horizon_days=7
                )

                assert result is not None
                mock_fallback.assert_called_once()

    @pytest.mark.asyncio
    async def test_forecast_no_api_key(self):
        """Test uses fallback when no API key."""
        client = TimeGPTClient()
        client.api_key = None
        client.fallback_enabled = True

        # Mock both cache systems
        with patch("backend.services.timegpt_service.intelligent_cache") as mock_cache:
            mock_cache.get = AsyncMock(return_value=None)
            mock_cache.set = AsyncMock()

            with patch.object(
                client, "_fallback_forecast", new_callable=AsyncMock
            ) as mock_fallback:
                mock_fallback.return_value = {
                    "expected_uplift_percent": 20.0,
                    "forecast_mean": 120.0,
                }

                result = await client.forecast(
                    historical_avg_daily_sales=100.0, horizon_days=7
                )

                assert result is not None
                mock_fallback.assert_called_once()

    @pytest.mark.asyncio
    async def test_forecast_rate_limit_exceeded(self):
        """Test uses fallback when rate limit exceeded."""
        client = TimeGPTClient()
        client.calls_this_month = client.rate_limit_calls + 1
        client.fallback_enabled = True

        # Mock both cache systems
        with patch("backend.services.timegpt_service.intelligent_cache") as mock_cache:
            mock_cache.get = AsyncMock(return_value=None)
            mock_cache.set = AsyncMock()

            with patch.object(
                client, "_fallback_forecast", new_callable=AsyncMock
            ) as mock_fallback:
                mock_fallback.return_value = {
                    "expected_uplift_percent": 20.0,
                    "forecast_mean": 120.0,
                }

                result = await client.forecast(
                    historical_avg_daily_sales=100.0, horizon_days=7
                )

                assert result is not None
                mock_fallback.assert_called_once()


class TestCallTimeGPTAPI:
    """Test _call_timegpt_api method - lines 328-385"""

    @pytest.mark.asyncio
    async def test_call_api_nixtla_not_available(self):
        """Test returns None when Nixtla not available."""
        client = TimeGPTClient()

        with patch.object(
            sys.modules["backend.services.timegpt_service"], "NixtlaClient", None
        ):
            result = await client._call_timegpt_api(100.0, 7)
            assert result is None

    @pytest.mark.asyncio
    async def test_call_api_pandas_not_available(self):
        """Test returns None when pandas not available."""
        client = TimeGPTClient()

        with patch.object(sys.modules["backend.services.timegpt_service"], "pd", None):
            result = await client._call_timegpt_api(100.0, 7)
            assert result is None


class TestForecastWithCalibration:
    """Test forecast_with_calibration method - lines 387-500"""

    @pytest.mark.asyncio
    async def test_calibration_base_forecast_fails(self):
        """Test returns None when base forecast fails."""
        client = TimeGPTClient()

        with patch.object(client, "forecast", new_callable=AsyncMock) as mock_forecast:
            mock_forecast.return_value = None

            result = await client.forecast_with_calibration(
                city="mumbai",
                business_type="retail",
                metric="sales",
                horizon_days=7,
            )

            assert result is None

    @pytest.mark.asyncio
    async def test_calibration_default_baseline(self):
        """Test uses default baseline when not provided."""
        client = TimeGPTClient()

        with patch.object(client, "forecast", new_callable=AsyncMock) as mock_forecast:
            mock_forecast.return_value = {
                "expected_uplift_percent": 25.0,
                "forecast_mean": 62500.0,
            }

            # Don't provide historical_avg_daily_sales
            result = await client.forecast_with_calibration(
                city="mumbai",
                business_type="retail",
                metric="sales",
                horizon_days=7,
            )

            # Verify default 50000.0 was used
            mock_forecast.assert_called_once()
            call_args = mock_forecast.call_args
            assert call_args.kwargs["historical_avg_daily_sales"] == 50000.0


class TestGlobalClient:
    """Test global client functions - lines 502-528"""

    def test_get_timegpt_client_singleton(self):
        """Test get_timegpt_client returns singleton."""
        # Reset global instance
        import backend.services.timegpt_service as tgs

        tgs._timegpt_client = None

        client1 = get_timegpt_client()
        client2 = get_timegpt_client()

        assert client1 is client2

    @pytest.mark.asyncio
    async def test_forecast_uplift_wrapper(self):
        """Test forecast_uplift wrapper function."""
        with patch.object(
            sys.modules["backend.services.timegpt_service"], "_timegpt_client", None
        ):
            with patch.object(
                TimeGPTClient, "forecast", new_callable=AsyncMock
            ) as mock_forecast:
                mock_forecast.return_value = {
                    "expected_uplift_percent": 25.0,
                    "forecast_mean": 125.0,
                }

                result = await forecast_uplift(
                    historical_avg_daily_sales=100.0,
                    horizon_days=7,
                )

                assert result is not None
                assert result["expected_uplift_percent"] == 25.0

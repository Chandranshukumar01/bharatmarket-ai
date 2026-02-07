from __future__ import annotations

from datetime import datetime, timedelta
from typing import Dict, Optional

from config.settings import get_settings


def _build_synthetic_series(avg_daily_sales: float, days: int = 30):
    try:
        import pandas as pd  # type: ignore
    except Exception:
        return None
    end_date = datetime.utcnow().date()
    start_date = end_date - timedelta(days=days - 1)
    dates = pd.date_range(start=start_date, end=end_date, freq="D")
    return pd.DataFrame(
        {
            "unique_id": ["series_1"] * len(dates),
            "ds": dates,
            "y": [float(avg_daily_sales)] * len(dates),
        }
    )


def forecast_uplift(
    *,
    historical_avg_daily_sales: float,
    horizon_days: int = 7,
    historical_series: Optional[list] = None,
) -> Optional[Dict[str, float]]:
    settings = get_settings()
    if not settings.timegpt_api_key:
        return None

    try:
        from nixtla import NixtlaClient  # type: ignore
    except Exception:
        return None

    if historical_avg_daily_sales <= 0:
        return None

    try:
        client = NixtlaClient(api_key=settings.timegpt_api_key)
        if historical_series:
            try:
                import pandas as pd  # type: ignore
            except Exception:
                return None
            df = pd.DataFrame(historical_series)
            if "ds" not in df.columns or "y" not in df.columns:
                return None
            df["ds"] = pd.to_datetime(df["ds"], errors="coerce")
            df = df.dropna(subset=["ds", "y"]).sort_values("ds")
            df["unique_id"] = "series_1"
            df = df[["unique_id", "ds", "y"]]
        else:
            df = _build_synthetic_series(historical_avg_daily_sales, days=30)
            if df is None:
                return None
        forecast_df = client.forecast(
            df=df,
            h=horizon_days,
            freq="D",
            model=settings.timegpt_model,
        )
    except Exception:
        return None

    try:
        target_col = None
        for col in forecast_df.columns:
            if col in {"unique_id", "ds"}:
                continue
            target_col = col
            break
        if not target_col:
            return None
        mean_forecast = float(forecast_df[target_col].mean())
    except Exception:
        return None

    uplift = (mean_forecast / historical_avg_daily_sales - 1.0) * 100.0
    return {
        "expected_uplift_percent": round(uplift, 2),
        "forecast_mean": round(mean_forecast, 2),
    }

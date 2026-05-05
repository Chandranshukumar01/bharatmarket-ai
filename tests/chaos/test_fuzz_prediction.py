from datetime import datetime

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from apps.backend.services.prediction_service import predict_festival_sales


@settings(deadline=5000, suppress_health_check=[HealthCheck.too_slow])
@given(
    target_date=st.dates(
        min_value=datetime(2020, 1, 1).date(), max_value=datetime(2030, 12, 31).date()
    ),
    category=st.text(min_size=1, max_size=50),
    is_holiday=st.booleans(),
)
@pytest.mark.asyncio
async def test_predict_festival_sales_fuzz(target_date, category, is_holiday):
    """
    Property-based test to ensure prediction service never crashes
    regardless of input inputs (valid or invalid).
    """
    try:
        # Convert date to datetime as expected by some internal logic likely
        dt = datetime.combine(target_date, datetime.min.time())

        result = await predict_festival_sales(
            city="jaipur",  # Fuzzing dates doesn't make sense if func doesn't take date. Fuzz strings instead.
            festival=category,  # Using category fuzz string as festival
            business_type=category,
            historical_avg_daily_sales=100.0,
        )

        # Invariants we expect:
        # 1. Result must be a dict
        assert isinstance(result, dict)
        # 2. Must contain data (basic check)
        assert result.get("prediction") is not None
        # 3. Revenue must be non-negative logic check
        revenue = result.get("prediction", {}).get("expected_revenue", {})
        assert revenue.get("normal_period", 0) >= 0
        assert revenue.get("festival_period", 0) >= 0

        # 4. Confidence must be between 0 and 1
        conf = result.get("confidence", result.get("prediction", {}).get("confidence"))
        assert 0.0 <= float(conf) <= 1.0, f"Invalid confidence: {conf}"

    except ValueError:
        # It is acceptable to raise ValueError for garbage inputs,
        # but NOT SystemError or Crash.
        pass
    except Exception as e:
        import sys
        import traceback

        print(
            f"CRASH INPUT: date={target_date}, cat={category}, holiday={is_holiday}",
            file=sys.stderr,
        )
        traceback.print_exc(file=sys.stderr)
        pytest.fail(f"Crashed. Error: {e}")

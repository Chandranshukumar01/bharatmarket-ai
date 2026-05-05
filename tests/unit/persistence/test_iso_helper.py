"""Tests for ISO datetime helper.

BEHAVIOR: _to_iso datetime serialization
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
"""

import pytest
from datetime import datetime


class TestIsoWithDatetime:
    """ISO serialization for datetime objects."""

    def test_datetime_converts_to_iso_string(self):
        """
        BEHAVIOR_ID: PERS_035
        BEHAVIOR: BEHAVIOR_ID: PERS_028
        """
        from apps.backend.core.persistence.service import _to_iso

        dt = datetime(2026, 3, 13, 10, 30, 45)
        result = _to_iso(dt)

        assert result == "2026-03-13T10:30:45"

    def test_datetime_with_microseconds(self):
        """
        BEHAVIOR_ID: PERS_036
        BEHAVIOR: BEHAVIOR_ID: PERS_029
        """
        from apps.backend.core.persistence.service import _to_iso

        dt = datetime(2026, 3, 13, 10, 30, 45, 123456)
        result = _to_iso(dt)

        assert "2026-03-13T10:30:45" in result


class TestIsoWithInvalidTypes:
    """Non-datetime types return None."""

    def test_string_returns_none(self):
        """
        BEHAVIOR_ID: PERS_037
        BEHAVIOR: BEHAVIOR_ID: PERS_030
        """
        from apps.backend.core.persistence.service import _to_iso

        assert _to_iso("string") is None

    def test_integer_returns_none(self):
        """
        BEHAVIOR_ID: PERS_038
        BEHAVIOR: BEHAVIOR_ID: PERS_031
        """
        from apps.backend.core.persistence.service import _to_iso

        assert _to_iso(123) is None

    def test_none_returns_none(self):
        """
        BEHAVIOR_ID: PERS_039
        BEHAVIOR: BEHAVIOR_ID: PERS_032
        """
        from apps.backend.core.persistence.service import _to_iso

        assert _to_iso(None) is None

    def test_dict_returns_none(self):
        """
        BEHAVIOR_ID: PERS_040
        BEHAVIOR: BEHAVIOR_ID: PERS_033
        """
        from apps.backend.core.persistence.service import _to_iso

        assert _to_iso({"key": "value"}) is None

    def test_list_returns_none(self):
        """
        BEHAVIOR_ID: PERS_041
        BEHAVIOR: BEHAVIOR_ID: PERS_034
        """
        from apps.backend.core.persistence.service import _to_iso

        assert _to_iso([1, 2, 3]) is None

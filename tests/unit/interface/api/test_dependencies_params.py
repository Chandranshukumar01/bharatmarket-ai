"""
Unit Tests: API Dependencies - Parameter Dataclasses

B-004 Coverage: Common parameters, pagination, search, filter parameters
"""

import pytest

from apps.backend.api.dependencies import (
    CommonParams,
    PaginationParams,
    SearchParams,
    DateRangeParams,
    FilterParams,
)


class TestCommonParams:
    """Test CommonParams dataclass."""

    def test_common_params_defaults(self):
        """
        BEHAVIOR_ID: INT_API_194
        BEHAVIOR: BEHAVIOR_ID: INT_API_122
        """
        params = CommonParams()
        
        assert params.limit == 100
        assert params.offset == 0
        assert params.sort_by is None
        assert params.sort_order == "desc"

    def test_common_params_custom_values(self):
        """
        BEHAVIOR_ID: INT_API_195
        BEHAVIOR: BEHAVIOR_ID: INT_API_123
        """
        params = CommonParams(limit=50, offset=10, sort_by="name", sort_order="asc")
        
        assert params.limit == 50
        assert params.offset == 10
        assert params.sort_by == "name"
        assert params.sort_order == "asc"


class TestPaginationParams:
    """Test PaginationParams dataclass."""

    def test_pagination_params_defaults(self):
        """
        BEHAVIOR_ID: INT_API_196
        BEHAVIOR: BEHAVIOR_ID: INT_API_124
        """
        params = PaginationParams()
        
        assert params.page == 1
        assert params.page_size == 20

    def test_pagination_params_custom_values(self):
        """
        BEHAVIOR_ID: INT_API_197
        BEHAVIOR: BEHAVIOR_ID: INT_API_125
        """
        params = PaginationParams(page=5, page_size=50)
        
        assert params.page == 5
        assert params.page_size == 50


class TestSearchParams:
    """Test SearchParams dataclass."""

    def test_search_params_defaults(self):
        """
        BEHAVIOR_ID: INT_API_198
        BEHAVIOR: BEHAVIOR_ID: INT_API_126
        """
        params = SearchParams()
        
        assert params.query is None
        assert params.fields is None

    def test_search_params_custom_values(self):
        """
        BEHAVIOR_ID: INT_API_199
        BEHAVIOR: BEHAVIOR_ID: INT_API_127
        """
        params = SearchParams(query="test", fields=["name", "email"])
        
        assert params.query == "test"
        assert params.fields == ["name", "email"]


class TestDateRangeParams:
    """Test DateRangeParams dataclass."""

    def test_date_range_params_defaults(self):
        """
        BEHAVIOR_ID: INT_API_200
        BEHAVIOR: BEHAVIOR_ID: INT_API_128
        """
        params = DateRangeParams()
        
        assert params.start_date is None
        assert params.end_date is None

    def test_date_range_params_custom_values(self):
        """
        BEHAVIOR_ID: INT_API_201
        BEHAVIOR: BEHAVIOR_ID: INT_API_129
        """
        from datetime import datetime
        start = datetime(2026, 1, 1)
        end = datetime(2026, 12, 31)
        
        params = DateRangeParams(start_date=start, end_date=end)
        
        assert params.start_date == start
        assert params.end_date == end


class TestFilterParams:
    """Test FilterParams dataclass."""

    def test_filter_params_defaults(self):
        """
        BEHAVIOR_ID: INT_API_202
        BEHAVIOR: BEHAVIOR_ID: INT_API_130
        """
        params = FilterParams()
        
        assert params.city is None
        assert params.festival is None
        assert params.category is None
        assert params.business_type is None

    def test_filter_params_custom_values(self):
        """
        BEHAVIOR_ID: INT_API_203
        BEHAVIOR: BEHAVIOR_ID: INT_API_131
        """
        params = FilterParams(
            city="Mumbai",
            festival="Diwali",
            category="retail",
            business_type="small_business"
        )
        
        assert params.city == "Mumbai"
        assert params.festival == "Diwali"
        assert params.category == "retail"
        assert params.business_type == "small_business"

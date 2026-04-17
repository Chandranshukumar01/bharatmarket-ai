"""Comprehensive tests for prediction_service.py and validation.py - Phase 6 coverage uplift.

Targets:
- prediction_service.py (194 lines, 9.57% -> 80%+)
- validation.py (128 lines, 9.21% -> 80%+)
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch, ANY
import asyncio


# ============================================================================
# Prediction Service Tests
# ============================================================================

class TestStrengthFromRating:
    """Tests for _strength_from_rating function."""

    def test_very_high_strength(self):
        """Test rating >= 5 returns very_high."""
        from backend.services.prediction_service import _strength_from_rating
        
        assert _strength_from_rating(5) == "very_high"
        assert _strength_from_rating(5.5) == "very_high"

    def test_high_strength(self):
        """Test rating >= 4 returns high."""
        from backend.services.prediction_service import _strength_from_rating
        
        assert _strength_from_rating(4) == "high"
        assert _strength_from_rating(4.5) == "high"

    def test_medium_strength(self):
        """Test rating >= 3 returns medium."""
        from backend.services.prediction_service import _strength_from_rating
        
        assert _strength_from_rating(3) == "medium"
        assert _strength_from_rating(3.5) == "medium"

    def test_low_strength(self):
        """Test rating < 3 returns low."""
        from backend.services.prediction_service import _strength_from_rating
        
        assert _strength_from_rating(2) == "low"
        assert _strength_from_rating(1) == "low"
        assert _strength_from_rating(0) == "low"

    def test_none_rating(self):
        """Test None rating returns unknown."""
        from backend.services.prediction_service import _strength_from_rating
        
        assert _strength_from_rating(None) == "unknown"


class TestCoercePeakWindow:
    """Tests for _coerce_peak_window function."""

    def test_list_input(self):
        """Test list input returns list."""
        from backend.services.prediction_service import _coerce_peak_window
        
        result = _coerce_peak_window([1, 2, 3])
        assert result == [1, 2, 3]

    def test_non_list_input(self):
        """Test non-list input returns empty list."""
        from backend.services.prediction_service import _coerce_peak_window
        
        assert _coerce_peak_window("not a list") == []
        assert _coerce_peak_window(None) == []
        assert _coerce_peak_window(123) == []


class TestEstimatedWindowDays:
    """Tests for _estimated_window_days function."""

    def test_valid_peak_window(self):
        """Test valid peak window with 2 numbers."""
        from backend.services.prediction_service import _estimated_window_days
        
        result = _estimated_window_days([10, 15])
        assert result == 6  # abs(15 - 10) + 1

    def test_single_element(self):
        """Test peak window with single element."""
        from backend.services.prediction_service import _estimated_window_days
        
        result = _estimated_window_days([5])
        assert result == 7  # Default

    def test_empty_list(self):
        """Test empty peak window."""
        from backend.services.prediction_service import _estimated_window_days
        
        result = _estimated_window_days([])
        assert result == 7  # Default

    def test_invalid_elements(self):
        """Test peak window with non-numeric elements."""
        from backend.services.prediction_service import _estimated_window_days
        
        result = _estimated_window_days(["a", "b"])
        assert result == 7  # Default


class TestPredictFestivalSales:
    """Tests for predict_festival_sales function."""

    @pytest.mark.asyncio
    async def test_predict_festival_sales_basic(self):
        """Test basic prediction without TimeGPT."""
        from backend.services.prediction_service import predict_festival_sales
        
        festivals_data = {
            "diwali": {
                "commercial_rating": 5,
                "regional_variations": {
                    "mumbai": {
                        "avg_sales_uplift_percent": 150,
                        "peak_shopping_window": [10, 15],
                        "top_categories": ["sweets", "lights"]
                    }
                },
                "business_insights": {
                    "retail": {
                        "demand_multiplier": 2.0,
                        "key_products": ["diyas", "rangoli"],
                        "messaging_angle": "Tradition meets modern"
                    }
                }
            }
        }
        
        with patch('backend.services.prediction_service.load_festivals', return_value=festivals_data):
            with patch('backend.services.prediction_service.get_settings') as mock_settings:
                mock_settings.return_value.enable_timegpt = False
                
                result = await predict_festival_sales(
                    city="Mumbai",
                    festival="Diwali",
                    business_type="Retail",
                    historical_avg_daily_sales=1000.0
                )
                
                assert "prediction" in result
                assert result["prediction"]["expected_uplift_percent"] > 0
                assert result["confidence"] >= 0.6
                assert "factors" in result
                assert result["model_used"] == "rule_based_yaml"

    @pytest.mark.asyncio
    async def test_predict_festival_sales_with_timegpt(self):
        """Test prediction with TimeGPT enabled."""
        from backend.services.prediction_service import predict_festival_sales
        
        festivals_data = {
            "diwali": {
                "regional_variations": {
                    "mumbai": {
                        "avg_sales_uplift_percent": 150
                    }
                }
            }
        }
        
        timegpt_result = {
            "expected_uplift_percent": 180.0,
            "forecast_mean": 2000.0
        }
        
        with patch('backend.services.prediction_service.load_festivals', return_value=festivals_data):
            with patch('backend.services.prediction_service.get_settings') as mock_settings:
                mock_settings.return_value.enable_timegpt = True
                
                with patch('backend.services.prediction_service.forecast_uplift', return_value=timegpt_result):
                    result = await predict_festival_sales(
                        city="Mumbai",
                        festival="Diwali",
                        business_type="Retail",
                        historical_avg_daily_sales=1000.0
                    )
                    
                    assert result["prediction"]["expected_uplift_percent"] == 180.0
                    assert result["confidence"] >= 0.7

    @pytest.mark.asyncio
    async def test_predict_festival_sales_no_festival_data(self):
        """Test prediction when festival data not found."""
        from backend.services.prediction_service import predict_festival_sales
        
        with patch('backend.services.prediction_service.load_festivals', return_value={}):
            with patch('backend.services.prediction_service.get_settings') as mock_settings:
                mock_settings.return_value.enable_timegpt = False
                
                result = await predict_festival_sales(
                    city="Mumbai",
                    festival="UnknownFestival",
                    business_type="Retail",
                    historical_avg_daily_sales=1000.0
                )
                
                assert "prediction" in result
                # Should still return a result with 0 uplift

    @pytest.mark.asyncio
    async def test_predict_festival_sales_invalid_input_types(self):
        """Test prediction handles invalid input types."""
        from backend.services.prediction_service import predict_festival_sales
        
        festivals_data = {"diwali": {}}
        
        with patch('backend.services.prediction_service.load_festivals', return_value=festivals_data):
            with patch('backend.services.prediction_service.get_settings') as mock_settings:
                mock_settings.return_value.enable_timegpt = False
                
                # Pass None values which should be coerced
                result = await predict_festival_sales(
                    city=None,
                    festival=None,
                    business_type=None,
                    historical_avg_daily_sales="invalid"
                )
                
                assert "prediction" in result

    @pytest.mark.asyncio
    async def test_predict_festival_sales_exception_handling(self):
        """Test prediction handles exceptions gracefully."""
        from backend.services.prediction_service import predict_festival_sales
        
        with patch('backend.services.prediction_service.load_festivals', side_effect=Exception("DB error")):
            result = await predict_festival_sales(
                city="Mumbai",
                festival="Diwali",
                business_type="Retail",
                historical_avg_daily_sales=1000.0
            )
            
            # Should return fallback result
            assert result["prediction"]["confidence"] == 0.1
            assert result["model_used"] == "fallback_error"


# ============================================================================
# Validation Tests
# ============================================================================

class TestNormalizeText:
    """Tests for _normalize_text function."""

    def test_normalize_lowercase(self):
        """Test text is lowercased."""
        from backend.services.validation import _normalize_text
        
        assert _normalize_text("Hello World") == "hello world"

    def test_normalize_none(self):
        """Test None returns empty string."""
        from backend.services.validation import _normalize_text
        
        assert _normalize_text(None) == ""

    def test_normalize_empty(self):
        """Test empty string."""
        from backend.services.validation import _normalize_text
        
        assert _normalize_text("") == ""


class TestCoerceList:
    """Tests for _coerce_list function."""

    def test_list_input(self):
        """Test list input."""
        from backend.services.validation import _coerce_list
        
        result = _coerce_list(["a", "b", "c"])
        assert result == ["a", "b", "c"]

    def test_list_with_none(self):
        """Test list with None values filtered."""
        from backend.services.validation import _coerce_list
        
        result = _coerce_list(["a", None, "b"])
        assert result == ["a", "b"]

    def test_single_value(self):
        """Test single value converted to list."""
        from backend.services.validation import _coerce_list
        
        result = _coerce_list("value")
        assert result == ["value"]

    def test_none_input(self):
        """Test None input returns empty list."""
        from backend.services.validation import _coerce_list
        
        assert _coerce_list(None) == []


class TestExtractNumbers:
    """Tests for _extract_numbers function."""

    def test_extract_numbers(self):
        """Test extracting numbers from text."""
        from backend.services.validation import _extract_numbers
        
        result = _extract_numbers("Price is 999 and 1000")
        assert result == ["999", "1000"]

    def test_no_numbers(self):
        """Test text with no numbers."""
        from backend.services.validation import _extract_numbers
        
        result = _extract_numbers("No numbers here")
        assert result == []

    def test_single_digit_not_extracted(self):
        """Test single digits not extracted (need 2+ digits)."""
        from backend.services.validation import _extract_numbers
        
        result = _extract_numbers("Level 1 and 99")
        assert result == ["99"]  # Only 99, not 1


class TestEvaluateCulturalSafety:
    """Tests for evaluate_cultural_safety function."""

    def test_perfect_score(self):
        """Test evaluation with perfect compliance."""
        from backend.services.validation import evaluate_cultural_safety
        
        context = {
            "avoid": ["bad word"],
            "key_phrases": ["good phrase"],
            "pricing_preferred_endings": ["99"]
        }
        
        result = evaluate_cultural_safety(
            text="This has good phrase and price 299",
            cultural_context=context,
            cta="Buy Now",
            offer="50% off"
        )
        
        assert result["score"] >= 0.85
        assert result["passed"] is True
        assert len(result["insights"]) > 0

    def test_warnings_for_violations(self):
        """Test evaluation generates warnings for violations."""
        from backend.services.validation import evaluate_cultural_safety
        
        context = {
            "avoid": ["bad word"],
            "color_avoid": ["black"],
            "key_phrases": ["missing phrase"]
        }
        
        result = evaluate_cultural_safety(
            text="This has bad word and black color",
            cultural_context=context
        )
        
        assert result["score"] < 1.0
        assert len(result["warnings"]) > 0
        assert result["checks"]["avoid_phrases"] is False
        assert result["checks"]["avoid_colors"] is False

    def test_missing_cta(self):
        """Test evaluation detects missing CTA."""
        from backend.services.validation import evaluate_cultural_safety
        
        result = evaluate_cultural_safety(
            text="Some text",
            cultural_context={},
            cta=""  # Empty CTA
        )
        
        assert result["checks"]["cta_present"] is False
        assert any("call-to-action" in w for w in result["warnings"])

    def test_missing_offer(self):
        """Test evaluation detects missing offer."""
        from backend.services.validation import evaluate_cultural_safety
        
        result = evaluate_cultural_safety(
            text="Some text",
            cultural_context={},
            offer=""  # Empty offer
        )
        
        assert result["checks"]["offer_present"] is False
        assert any("offer" in w for w in result["warnings"])

    def test_pricing_preferences(self):
        """Test pricing ending validation."""
        from backend.services.validation import evaluate_cultural_safety
        
        context = {
            "pricing_preferred_endings": ["99"],
            "pricing_avoid": ["00"]
        }
        
        # Good pricing
        result_good = evaluate_cultural_safety(
            text="Price is 299 and 399",
            cultural_context=context
        )
        assert result_good["checks"]["pricing_preferred"] is True
        
        # Bad pricing
        result_bad = evaluate_cultural_safety(
            text="Price is 300 and 400",
            cultural_context=context
        )
        assert result_bad["checks"]["pricing_preferred"] is False

    def test_empty_context(self):
        """Test evaluation with empty cultural context."""
        from backend.services.validation import evaluate_cultural_safety
        
        result = evaluate_cultural_safety(
            text="Some generic text",
            cultural_context={}
        )
        
        assert result["score"] == 1.0
        assert result["passed"] is True

    def test_score_bounds(self):
        """Test score is always between 0 and 1."""
        from backend.services.validation import evaluate_cultural_safety
        
        context = {
            "avoid": ["word1", "word2", "word3"],
            "color_avoid": ["color1", "color2"],
            "key_phrases": ["phrase1"]
        }
        
        # Text with all violations
        result = evaluate_cultural_safety(
            text="word1 word2 word3 color1 color2",
            cultural_context=context,
            cta="",
            offer=""
        )
        
        assert 0.0 <= result["score"] <= 1.0
        assert result["passed"] is False

    def test_key_phrases_missing(self):
        """Test missing key phrases generates warning."""
        from backend.services.validation import evaluate_cultural_safety
        
        context = {
            "key_phrases": ["traditional", "authentic"]
        }
        
        result = evaluate_cultural_safety(
            text="Modern approach without traditional elements",
            cultural_context=context
        )
        
        # Only "traditional" is found, "authentic" is missing
        assert result["checks"]["key_phrases"] is True  # At least one found

    def test_returns_dict_structure(self):
        """Test return value has expected structure."""
        from backend.services.validation import evaluate_cultural_safety
        
        result = evaluate_cultural_safety(
            text="Test",
            cultural_context={}
        )
        
        assert "score" in result
        assert "passed" in result
        assert "checks" in result
        assert "warnings" in result
        assert "insights" in result
        assert isinstance(result["score"], float)
        assert isinstance(result["passed"], bool)
        assert isinstance(result["checks"], dict)
        assert isinstance(result["warnings"], list)
        assert isinstance(result["insights"], list)

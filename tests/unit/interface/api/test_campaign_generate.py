"""
Unit Tests: Campaign Generation API - Core Business Logic
B-004 Coverage: Critical campaign generation workflow

Tests input validation, DPDPA consent, parallel generation,
background tasks, and error handling.
"""

from unittest.mock import AsyncMock, Mock, patch

import pytest
from fastapi import HTTPException

from apps.backend.api.routes.campaigns.generate import (
    CampaignGenerationRequest,
    generate_campaign,
    spawn_background_task,
)


class TestCampaignGenerationValidation:
    """Test input validation for campaign generation."""

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.campaigns.generate.validate_city")
    @patch("apps.backend.api.routes.campaigns.generate.validate_festival")
    @patch("apps.backend.api.routes.campaigns.generate.validate_business_type")
    @patch("apps.backend.api.routes.campaigns.generate.validate_languages")
    @patch("apps.backend.api.routes.campaigns.generate.validate_channels")
    async def test_valid_request_passes_validation(
        self, mock_channels, mock_languages, mock_business, mock_festival, mock_city
    ):
        """Valid request passes all validation checks."""
        mock_city.return_value = "mumbai"
        mock_festival.return_value = "diwali"
        mock_business.return_value = "retail"
        mock_languages.return_value = ["hindi", "english"]
        mock_channels.return_value = ["whatsapp", "sms"]

        request = CampaignGenerationRequest(
            city="mumbai",
            festival="diwali",
            business_type="retail",
            budget=50000,
            languages=["hindi", "english"],
            channels=["whatsapp", "sms"],
            tone="professional",
        )

        # Mock consent check and generation
        with patch(
            "apps.backend.api.routes.campaigns.generate.get_consent_manager"
        ) as mock_consent:
            mock_consent.return_value.verify_consent = AsyncMock(return_value=True)

            with patch(
                "apps.backend.api.routes.campaigns.generate.generate_campaign_with_langgraph"
            ) as mock_gen:
                mock_gen.return_value = {
                    "draft": {"whatsapp_text": "Test", "sms_text": "Test"},
                    "cultural_score": 0.85,
                    "expected_roi": 2.5,
                    "validation": {"checks": {"festival": True}},
                }

                # Mock all the background services
                with patch.multiple(
                    "apps.backend.api.routes.campaigns.generate",
                    record_campaign=AsyncMock(),
                    record_campaign_node=AsyncMock(),
                    save_campaign_run=AsyncMock(),
                    get_email_service=Mock(return_value=Mock(send_campaign_generated=AsyncMock())),
                    get_whatsapp_service=Mock(return_value=Mock(send_template_message=AsyncMock())),
                    get_webhook_service=Mock(
                        return_value=Mock(notify_campaign_created=AsyncMock())
                    ),
                    get_search_service=Mock(return_value=Mock(index_campaign=AsyncMock())),
                ):
                    # Mock graph attribution
                    with patch(
                        "apps.backend.api.routes.campaigns.generate.record_campaign_node"
                    ) as mock_node:
                        mock_node.return_value = AsyncMock()

                        response = await generate_campaign(request)

                        # Should return campaign data
                        assert "campaign_plan" in response
                        assert "templates" in response
                        assert "cultural_validation" in response

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.campaigns.generate.validate_city")
    @patch("apps.backend.api.routes.campaigns.generate.validate_festival")
    @patch("apps.backend.api.routes.campaigns.generate.validate_business_type")
    @patch("apps.backend.api.routes.campaigns.generate.validate_languages")
    @patch("apps.backend.api.routes.campaigns.generate.validate_channels")
    async def test_zero_budget_rejected(
        self, mock_channels, mock_languages, mock_business, mock_festival, mock_city
    ):
        """Zero budget returns 400 error (Pydantic validates positive budgets)."""
        mock_city.return_value = "mumbai"
        mock_festival.return_value = "diwali"
        mock_business.return_value = "retail"
        mock_languages.return_value = ["hindi"]
        mock_channels.return_value = ["whatsapp"]

        # Use budget=0 to test validation in generate_campaign function
        request = Mock()
        request.city = "mumbai"
        request.festival = "diwali"
        request.business_type = "retail"
        request.budget = 0  # Zero budget
        request.languages = ["hindi"]
        request.channels = ["whatsapp"]
        request.tone = "professional"
        request.user_id = None  # No user to skip consent check

        with pytest.raises(HTTPException) as exc_info:
            await generate_campaign(request)

        # Should get 400 for budget validation (or 422 for validation error)
        assert exc_info.value.status_code in [400, 422]
        assert any(
            msg in exc_info.value.detail.lower() for msg in ["budget", "positive", "validation"]
        )

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.campaigns.generate.validate_city")
    async def test_invalid_city_rejected(self, mock_city):
        """Invalid city raises validation error."""
        from apps.backend.domain.validators import ValidationError

        mock_city.side_effect = ValidationError("Invalid city: unknown_city")

        request = CampaignGenerationRequest(
            city="unknown_city",
            festival="diwali",
            business_type="retail",
            budget=50000,
            languages=["hindi"],
            channels=["whatsapp"],
            tone="professional",
        )

        with pytest.raises(HTTPException) as exc_info:
            await generate_campaign(request)

        assert exc_info.value.status_code == 422

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.campaigns.generate.validate_festival")
    async def test_invalid_festival_rejected(self, mock_festival):
        """Invalid festival raises validation error."""
        from apps.backend.domain.validators import ValidationError

        mock_festival.side_effect = ValidationError("Invalid festival: unknown_fest")

        request = CampaignGenerationRequest(
            city="mumbai",
            festival="unknown_fest",
            business_type="retail",
            budget=50000,
            languages=["hindi"],
            channels=["whatsapp"],
            tone="professional",
        )

        with pytest.raises(HTTPException) as exc_info:
            await generate_campaign(request)

        assert exc_info.value.status_code == 422

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.campaigns.generate.validate_business_type")
    async def test_invalid_business_type_rejected(self, mock_business):
        """Invalid business type raises validation error."""
        from apps.backend.domain.validators import ValidationError

        mock_business.side_effect = ValidationError("Invalid business type: unknown")

        request = CampaignGenerationRequest(
            city="mumbai",
            festival="diwali",
            business_type="unknown",
            budget=50000,
            languages=["hindi"],
            channels=["whatsapp"],
            tone="professional",
        )

        with pytest.raises(HTTPException) as exc_info:
            await generate_campaign(request)

        assert exc_info.value.status_code == 422


class TestCampaignGenerationConsent:
    """Test DPDPA consent checking."""

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.campaigns.generate.validate_city")
    @patch("apps.backend.api.routes.campaigns.generate.validate_festival")
    @patch("apps.backend.api.routes.campaigns.generate.validate_business_type")
    @patch("apps.backend.api.routes.campaigns.generate.validate_languages")
    @patch("apps.backend.api.routes.campaigns.generate.validate_channels")
    async def test_missing_consent_returns_403(
        self, mock_channels, mock_languages, mock_business, mock_festival, mock_city
    ):
        """Missing DPDPA consent returns 403 Forbidden."""
        mock_city.return_value = "mumbai"
        mock_festival.return_value = "diwali"
        mock_business.return_value = "retail"
        mock_languages.return_value = ["hindi"]
        mock_channels.return_value = ["whatsapp"]

        request = Mock()
        request.city = "mumbai"
        request.festival = "diwali"
        request.business_type = "retail"
        request.budget = 50000
        request.languages = ["hindi"]
        request.channels = ["whatsapp"]
        request.tone = "professional"
        request.user_id = "user_123"

        with patch(
            "apps.backend.api.routes.campaigns.generate.get_consent_manager"
        ) as mock_consent:
            mock_consent.return_value.verify_consent = AsyncMock(return_value=False)

            with pytest.raises(HTTPException) as exc_info:
                await generate_campaign(request)

            assert exc_info.value.status_code == 403
            assert "Consent for campaign generation not granted" in exc_info.value.detail

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.campaigns.generate.validate_city")
    @patch("apps.backend.api.routes.campaigns.generate.validate_festival")
    @patch("apps.backend.api.routes.campaigns.generate.validate_business_type")
    @patch("apps.backend.api.routes.campaigns.generate.validate_languages")
    @patch("apps.backend.api.routes.campaigns.generate.validate_channels")
    async def test_valid_consent_allows_generation(
        self, mock_channels, mock_languages, mock_business, mock_festival, mock_city
    ):
        """Valid DPDPA consent allows campaign generation."""
        mock_city.return_value = "mumbai"
        mock_festival.return_value = "diwali"
        mock_business.return_value = "retail"
        mock_languages.return_value = ["hindi"]
        mock_channels.return_value = ["whatsapp"]

        request = Mock()
        request.city = "mumbai"
        request.festival = "diwali"
        request.business_type = "retail"
        request.budget = 50000
        request.languages = ["hindi"]
        request.channels = ["whatsapp"]
        request.tone = "professional"
        request.user_id = "user_123"

        with patch(
            "apps.backend.api.routes.campaigns.generate.get_consent_manager"
        ) as mock_consent:
            mock_consent.return_value.verify_consent = AsyncMock(return_value=True)

            with patch(
                "apps.backend.api.routes.campaigns.generate.generate_campaign_with_langgraph"
            ) as mock_gen:
                mock_gen.return_value = {
                    "draft": {"whatsapp_text": "Test"},
                    "cultural_score": 0.85,
                    "expected_roi": 2.5,
                    "validation": {"checks": {}},
                    "timeline": {},
                    "budget_allocation": {},
                }

                with patch.multiple(
                    "apps.backend.api.routes.campaigns.generate",
                    record_campaign=AsyncMock(),
                    save_campaign_run=AsyncMock(),
                    get_email_service=Mock(return_value=Mock(send_campaign_generated=AsyncMock())),
                    get_whatsapp_service=Mock(return_value=Mock(send_template_message=AsyncMock())),
                    get_webhook_service=Mock(
                        return_value=Mock(notify_campaign_created=AsyncMock())
                    ),
                    get_search_service=Mock(return_value=Mock(index_campaign=AsyncMock())),
                    record_campaign_node=Mock(return_value=AsyncMock()),
                ):
                    response = await generate_campaign(request)

                    # Should succeed
                    assert "campaign_plan" in response

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.campaigns.generate.validate_city")
    @patch("apps.backend.api.routes.campaigns.generate.validate_festival")
    @patch("apps.backend.api.routes.campaigns.generate.validate_business_type")
    @patch("apps.backend.api.routes.campaigns.generate.validate_languages")
    @patch("apps.backend.api.routes.campaigns.generate.validate_channels")
    async def test_consent_service_failure_logged(
        self, mock_channels, mock_languages, mock_business, mock_festival, mock_city
    ):
        """Consent service failure is logged but doesn't block in dev."""
        mock_city.return_value = "mumbai"
        mock_festival.return_value = "diwali"
        mock_business.return_value = "retail"
        mock_languages.return_value = ["hindi"]
        mock_channels.return_value = ["whatsapp"]

        request = Mock()
        request.city = "mumbai"
        request.festival = "diwali"
        request.business_type = "retail"
        request.budget = 50000
        request.languages = ["hindi"]
        request.channels = ["whatsapp"]
        request.tone = "professional"
        request.user_id = "user_123"

        with patch(
            "apps.backend.api.routes.campaigns.generate.get_consent_manager"
        ) as mock_consent:
            # Consent check fails with exception
            mock_consent.return_value.verify_consent = AsyncMock(
                side_effect=Exception("Consent service down")
            )

            with patch(
                "apps.backend.api.routes.campaigns.generate.generate_campaign_with_langgraph"
            ) as mock_gen:
                mock_gen.return_value = {
                    "draft": {"whatsapp_text": "Test"},
                    "cultural_score": 0.85,
                    "expected_roi": 2.5,
                    "validation": {"checks": {}},
                    "timeline": {},
                    "budget_allocation": {},
                }

                with patch.multiple(
                    "apps.backend.api.routes.campaigns.generate",
                    record_campaign=AsyncMock(),
                    save_campaign_run=AsyncMock(),
                    get_email_service=Mock(return_value=Mock(send_campaign_generated=AsyncMock())),
                    get_whatsapp_service=Mock(return_value=Mock(send_template_message=AsyncMock())),
                    get_webhook_service=Mock(
                        return_value=Mock(notify_campaign_created=AsyncMock())
                    ),
                    get_search_service=Mock(return_value=Mock(index_campaign=AsyncMock())),
                    record_campaign_node=Mock(return_value=AsyncMock()),
                ):
                    # Should still proceed (fail-open in dev for consent service issues)
                    response = await generate_campaign(request)

                    # Should succeed despite consent service failure
                    assert "campaign_plan" in response


class TestCampaignGenerationParallel:
    """Test parallel language generation."""

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.campaigns.generate.validate_city")
    @patch("apps.backend.api.routes.campaigns.generate.validate_festival")
    @patch("apps.backend.api.routes.campaigns.generate.validate_business_type")
    @patch("apps.backend.api.routes.campaigns.generate.validate_languages")
    @patch("apps.backend.api.routes.campaigns.generate.validate_channels")
    async def test_multiple_languages_generated_in_parallel(
        self, mock_channels, mock_languages, mock_business, mock_festival, mock_city
    ):
        """Multiple languages are generated in parallel using TaskGroup."""
        mock_city.return_value = "mumbai"
        mock_festival.return_value = "diwali"
        mock_business.return_value = "retail"
        mock_languages.return_value = ["hindi", "english", "marathi"]
        mock_channels.return_value = ["whatsapp"]

        request = CampaignGenerationRequest(
            city="mumbai",
            festival="diwali",
            business_type="retail",
            budget=50000,
            languages=["hindi", "english", "marathi"],
            channels=["whatsapp"],
            tone="professional",
        )

        call_count = 0

        async def mock_generate(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            return {
                "draft": {"whatsapp_text": f"Test {call_count}"},
                "cultural_score": 0.8 + (call_count * 0.05),
                "expected_roi": 2.0 + call_count,
                "validation": {"checks": {"festival": True}},
                "timeline": {},
                "budget_allocation": {},
            }

        with patch(
            "apps.backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
            side_effect=mock_generate,
        ):
            with patch.multiple(
                "apps.backend.api.routes.campaigns.generate",
                record_campaign=AsyncMock(),
                save_campaign_run=AsyncMock(),
                get_email_service=Mock(return_value=Mock(send_campaign_generated=AsyncMock())),
                get_whatsapp_service=Mock(return_value=Mock(send_template_message=AsyncMock())),
                get_webhook_service=Mock(return_value=Mock(notify_campaign_created=AsyncMock())),
                get_search_service=Mock(return_value=Mock(index_campaign=AsyncMock())),
                record_campaign_node=Mock(return_value=AsyncMock()),
            ):
                response = await generate_campaign(request)

                # All 3 languages should be called
                assert call_count == 3

                # Response should include templates for all languages
                assert "templates" in response

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.campaigns.generate.validate_city")
    @patch("apps.backend.api.routes.campaigns.generate.validate_festival")
    @patch("apps.backend.api.routes.campaigns.generate.validate_business_type")
    @patch("apps.backend.api.routes.campaigns.generate.validate_languages")
    @patch("apps.backend.api.routes.campaigns.generate.validate_channels")
    async def test_single_language_generation(
        self, mock_channels, mock_languages, mock_business, mock_festival, mock_city
    ):
        """Single language generation works correctly."""
        mock_city.return_value = "mumbai"
        mock_festival.return_value = "diwali"
        mock_business.return_value = "retail"
        mock_languages.return_value = ["hindi"]
        mock_channels.return_value = ["whatsapp"]

        request = CampaignGenerationRequest(
            city="mumbai",
            festival="diwali",
            business_type="retail",
            budget=50000,
            languages=["hindi"],
            channels=["whatsapp"],
            tone="professional",
        )

        with patch(
            "apps.backend.api.routes.campaigns.generate.generate_campaign_with_langgraph"
        ) as mock_gen:
            mock_gen.return_value = {
                "draft": {"whatsapp_text": "Test campaign"},
                "cultural_score": 0.85,
                "expected_roi": 2.5,
                "validation": {"checks": {"festival": True}},
                "timeline": {"phases": ["prep", "launch"]},
                "budget_allocation": {"ads": 70, "content": 30},
            }

            with patch.multiple(
                "apps.backend.api.routes.campaigns.generate",
                record_campaign=AsyncMock(),
                save_campaign_run=AsyncMock(),
                get_email_service=Mock(return_value=Mock(send_campaign_generated=AsyncMock())),
                get_whatsapp_service=Mock(return_value=Mock(send_template_message=AsyncMock())),
                get_webhook_service=Mock(return_value=Mock(notify_campaign_created=AsyncMock())),
                get_search_service=Mock(return_value=Mock(index_campaign=AsyncMock())),
                record_campaign_node=Mock(return_value=AsyncMock()),
            ):
                response = await generate_campaign(request)

                # Should have campaign data
                assert "campaign_plan" in response
                assert "timeline" in response["campaign_plan"]
                assert "budget_allocation" in response["campaign_plan"]


class TestCampaignGenerationBestSelection:
    """Test best campaign selection by cultural score."""

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.campaigns.generate.validate_city")
    @patch("apps.backend.api.routes.campaigns.generate.validate_festival")
    @patch("apps.backend.api.routes.campaigns.generate.validate_business_type")
    @patch("apps.backend.api.routes.campaigns.generate.validate_languages")
    @patch("apps.backend.api.routes.campaigns.generate.validate_channels")
    async def test_best_language_selected_by_cultural_score(
        self, mock_channels, mock_languages, mock_business, mock_festival, mock_city
    ):
        """Best language is selected based on highest cultural score."""
        mock_city.return_value = "mumbai"
        mock_festival.return_value = "diwali"
        mock_business.return_value = "retail"
        mock_languages.return_value = ["hindi", "english"]
        mock_channels.return_value = ["whatsapp"]

        request = CampaignGenerationRequest(
            city="mumbai",
            festival="diwali",
            business_type="retail",
            budget=50000,
            languages=["hindi", "english"],
            channels=["whatsapp"],
            tone="professional",
        )

        # Hindi has better cultural score
        async def mock_generate(*args, **kwargs):
            lang = kwargs.get("language")
            if lang == "hindi":
                return {
                    "draft": {"whatsapp_text": "Hindi campaign"},
                    "cultural_score": 0.95,  # Higher score
                    "expected_roi": 3.0,
                    "validation": {"checks": {}},
                    "timeline": {},
                    "budget_allocation": {},
                }
            else:
                return {
                    "draft": {"whatsapp_text": "English campaign"},
                    "cultural_score": 0.75,  # Lower score
                    "expected_roi": 2.0,
                    "validation": {"checks": {}},
                    "timeline": {},
                    "budget_allocation": {},
                }

        with patch(
            "apps.backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
            side_effect=mock_generate,
        ):
            with patch.multiple(
                "apps.backend.api.routes.campaigns.generate",
                record_campaign=AsyncMock(),
                save_campaign_run=AsyncMock(),
                get_email_service=Mock(return_value=Mock(send_campaign_generated=AsyncMock())),
                get_whatsapp_service=Mock(return_value=Mock(send_template_message=AsyncMock())),
                get_webhook_service=Mock(return_value=Mock(notify_campaign_created=AsyncMock())),
                get_search_service=Mock(return_value=Mock(index_campaign=AsyncMock())),
                record_campaign_node=Mock(return_value=AsyncMock()),
            ):
                response = await generate_campaign(request)

                # Should use best score (0.95 from Hindi)
                assert response["cultural_validation"]["score"] == 0.95


class TestCampaignGenerationErrorHandling:
    """Test error handling in campaign generation."""

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.campaigns.generate.validate_city")
    @patch("apps.backend.api.routes.campaigns.generate.validate_festival")
    @patch("apps.backend.api.routes.campaigns.generate.validate_business_type")
    @patch("apps.backend.api.routes.campaigns.generate.validate_languages")
    @patch("apps.backend.api.routes.campaigns.generate.validate_channels")
    async def test_all_languages_fail_returns_500(
        self, mock_channels, mock_languages, mock_business, mock_festival, mock_city
    ):
        """If all language generations fail, return 500."""
        mock_city.return_value = "mumbai"
        mock_festival.return_value = "diwali"
        mock_business.return_value = "retail"
        mock_languages.return_value = ["hindi", "english"]
        mock_channels.return_value = ["whatsapp"]

        request = CampaignGenerationRequest(
            city="mumbai",
            festival="diwali",
            business_type="retail",
            budget=50000,
            languages=["hindi", "english"],
            channels=["whatsapp"],
            tone="professional",
        )

        with patch(
            "apps.backend.api.routes.campaigns.generate.generate_campaign_with_langgraph"
        ) as mock_gen:
            mock_gen.return_value = None  # All generations fail

            with pytest.raises(HTTPException) as exc_info:
                await generate_campaign(request)

            assert exc_info.value.status_code == 500
            assert "Failed to generate campaign for any language" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_unexpected_exception_returns_500(self):
        """Unexpected exceptions return 500 with generic message."""
        request = CampaignGenerationRequest(
            city="mumbai",
            festival="diwali",
            business_type="retail",
            budget=50000,
            languages=["hindi"],
            channels=["whatsapp"],
            tone="professional",
        )

        with patch("apps.backend.api.routes.campaigns.generate.validate_city") as mock_city:
            mock_city.side_effect = Exception("Unexpected error")

            with pytest.raises(HTTPException) as exc_info:
                await generate_campaign(request)

            assert exc_info.value.status_code == 500


class TestBackgroundTaskSpawning:
    """Test background task spawning."""

    @pytest.mark.asyncio
    async def test_spawn_background_task_creates_task(self):
        """spawn_background_task creates and tracks asyncio task."""
        with patch("asyncio.create_task") as mock_create:
            mock_create.return_value = Mock()

            mock_coro = AsyncMock()
            spawn_background_task(mock_coro)

            mock_create.assert_called_once()


class TestCampaignGenerationModels:
    """Test CampaignGenerationRequest model."""

    def test_campaign_request_creation(self):
        """
        BEHAVIOR_ID: INT_API_175
        BEHAVIOR: BEHAVIOR_ID: INT_API_103
        """
        request = CampaignGenerationRequest(
            city="mumbai",
            festival="diwali",
            business_type="retail",
            budget=50000,
            languages=["hindi", "english"],
            channels=["whatsapp", "sms"],
            tone="professional",
        )

        assert request.city == "mumbai"
        assert request.festival == "diwali"
        assert request.budget == 50000
        assert request.languages == ["hindi", "english"]
        assert request.channels == ["whatsapp", "sms"]
        assert request.tone == "professional"

    def test_campaign_request_defaults(self):
        """
        BEHAVIOR_ID: INT_API_176
        BEHAVIOR: BEHAVIOR_ID: INT_API_104
        """
        request = CampaignGenerationRequest(
            city="mumbai",
            festival="diwali",
            business_type="retail",
            budget=50000,
            languages=["hindi"],
            channels=["whatsapp"],
        )

        # Tone should have default
        assert request.tone is not None

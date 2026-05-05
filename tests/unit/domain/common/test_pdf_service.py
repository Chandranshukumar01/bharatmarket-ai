"""Risk-based comprehensive tests for PDF Export Service.

Risk Score: 0.85 (Data ingestion - edge-case explosion module)
Focus: PDF generation, unicode support, progress callbacks, error handling, empty data
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from apps.backend.domain.common.pdf_service import (
    PDFExportService,
    get_pdf_service,
)

# ============================================================================
# A. PDF EXPORT SERVICE - INITIALIZATION
# ============================================================================


class TestPDFServiceInitialization:
    """CRITICAL: Must initialize with correct state."""

    def test_initializes_with_settings(self):
        """
        BEHAVIOR_ID: PDF_001
        BEHAVIOR: Must load settings on init.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=True)
            service = PDFExportService()
            assert service.enabled is True

    def test_respects_disabled_setting(self):
        """
        BEHAVIOR_ID: PDF_002
        BEHAVIOR: Must respect disabled PDF export.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=False)
            service = PDFExportService()
            assert service.enabled is False


# ============================================================================
# B. PDF EXPORT SERVICE - DISABLED STATE
# ============================================================================


class TestPDFServiceDisabled:
    """HIGH: Must handle disabled state gracefully."""

    @pytest.mark.asyncio
    async def test_returns_none_when_disabled_campaign(self):
        """
        BEHAVIOR_ID: PDF_003
        BEHAVIOR: Must return None when disabled for campaign.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=False)
            service = PDFExportService()

            result = await service.generate_campaign_report([])
            assert result is None

    @pytest.mark.asyncio
    async def test_returns_none_when_disabled_analytics(self):
        """
        BEHAVIOR_ID: PDF_004
        BEHAVIOR: Must return None when disabled for analytics.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=False)
            service = PDFExportService()

            result = await service.generate_analytics_report({})
            assert result is None

    @pytest.mark.asyncio
    async def test_logs_disabled(self):
        """
        BEHAVIOR_ID: PDF_005
        BEHAVIOR: Must log when PDF export is disabled.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=False)
            service = PDFExportService()

            with patch("apps.backend.domain.common.pdf_service.logger") as mock_logger:
                await service.generate_campaign_report([])
                mock_logger.info.assert_called_once()


# ============================================================================
# C. PDF EXPORT SERVICE - CAMPAIGN REPORT GENERATION
# ============================================================================


class TestCampaignReportGeneration:
    """CRITICAL: Must generate campaign PDF reports."""

    @pytest.mark.asyncio
    async def test_generates_campaign_report(self, test_city_mumbai):
        """
        BEHAVIOR_ID: PDF_006
        BEHAVIOR: Must generate campaign report successfully.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=True)
            service = PDFExportService()

            campaigns = [
                {
                    "city": test_city_mumbai,
                    "festival": "diwali",
                    "business_type": "retail",
                    "expected_roi": 2.5,
                    "cultural_score": 0.85,
                }
            ]

            with patch(
                "apps.backend.domain.common.pdf_service.anyio.to_thread.run_sync", AsyncMock()
            ):
                result = await service.generate_campaign_report(campaigns)

                assert result is not None
                assert isinstance(result, bytes)

    @pytest.mark.asyncio
    async def test_generates_report_with_progress_callback(self, test_city_mumbai):
        """
        BEHAVIOR_ID: PDF_007
        BEHAVIOR: Must call progress callback during generation.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=True)
            service = PDFExportService()

            progress_calls = []

            def progress_callback(pct):
                progress_calls.append(pct)

            campaigns = [
                {
                    "city": test_city_mumbai,
                    "festival": "diwali",
                    "business_type": "retail",
                    "expected_roi": 2.0,
                }
            ]

            with patch(
                "apps.backend.domain.common.pdf_service.anyio.to_thread.run_sync", AsyncMock()
            ):
                await service.generate_campaign_report(campaigns, progress_callback)

                assert len(progress_calls) > 0
                assert 100 in progress_calls  # Should reach 100%

    @pytest.mark.asyncio
    async def test_handles_empty_campaigns(self):
        """
        BEHAVIOR_ID: PDF_008
        BEHAVIOR: Must handle empty campaigns list.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=True)
            service = PDFExportService()

            with patch(
                "apps.backend.domain.common.pdf_service.anyio.to_thread.run_sync", AsyncMock()
            ):
                result = await service.generate_campaign_report([])

                assert result is not None

    @pytest.mark.asyncio
    async def test_handles_many_campaigns(self):
        """
        BEHAVIOR_ID: PDF_009
        BEHAVIOR: Must handle many campaigns (limited to 50).
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=True)
            service = PDFExportService()

            campaigns = [
                {
                    "city": f"city_{i}",
                    "festival": "diwali",
                    "business_type": "retail",
                    "expected_roi": 2.0,
                }
                for i in range(100)  # More than 50
            ]

            with patch(
                "apps.backend.domain.common.pdf_service.anyio.to_thread.run_sync", AsyncMock()
            ):
                result = await service.generate_campaign_report(campaigns)

                assert result is not None

    @pytest.mark.asyncio
    async def test_handles_missing_campaign_fields(self, test_city_mumbai):
        """
        BEHAVIOR_ID: PDF_010
        BEHAVIOR: Must handle missing optional fields.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=True)
            service = PDFExportService()

            campaigns = [{"city": test_city_mumbai}]  # Missing other fields

            with patch(
                "apps.backend.domain.common.pdf_service.anyio.to_thread.run_sync", AsyncMock()
            ):
                result = await service.generate_campaign_report(campaigns)

                assert result is not None


# ============================================================================
# D. PDF EXPORT SERVICE - ANALYTICS REPORT GENERATION
# ============================================================================


class TestAnalyticsReportGeneration:
    """CRITICAL: Must generate analytics PDF reports."""

    @pytest.mark.asyncio
    async def test_generates_analytics_report(self):
        """
        BEHAVIOR_ID: PDF_011
        BEHAVIOR: Must generate analytics report successfully.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=True)
            service = PDFExportService()

            analytics_data = {
                "period": "2026-Q1",
                "metrics": {
                    "total_campaigns": 100,
                    "avg_roi": 2.5,
                    "total_revenue": 500000,
                },
            }

            with patch(
                "apps.backend.domain.common.pdf_service.anyio.to_thread.run_sync", AsyncMock()
            ):
                result = await service.generate_analytics_report(analytics_data)

                assert result is not None
                assert isinstance(result, bytes)

    @pytest.mark.asyncio
    async def test_generates_analytics_with_progress(self):
        """
        BEHAVIOR_ID: PDF_012
        BEHAVIOR: Must call progress callback for analytics.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=True)
            service = PDFExportService()

            progress_calls = []

            def progress_callback(pct):
                progress_calls.append(pct)

            analytics_data = {"period": "2026-Q1", "metrics": {}}

            with patch(
                "apps.backend.domain.common.pdf_service.anyio.to_thread.run_sync", AsyncMock()
            ):
                await service.generate_analytics_report(analytics_data, progress_callback)

                assert len(progress_calls) > 0
                assert 100 in progress_calls

    @pytest.mark.asyncio
    async def test_handles_missing_analytics_fields(self):
        """
        BEHAVIOR_ID: PDF_013
        BEHAVIOR: Must handle missing analytics fields.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=True)
            service = PDFExportService()

            analytics_data = {}  # Empty data

            with patch(
                "apps.backend.domain.common.pdf_service.anyio.to_thread.run_sync", AsyncMock()
            ):
                result = await service.generate_analytics_report(analytics_data)

                assert result is not None

    @pytest.mark.asyncio
    async def test_handles_empty_metrics(self):
        """
        BEHAVIOR_ID: PDF_014
        BEHAVIOR: Must handle empty metrics.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=True)
            service = PDFExportService()

            analytics_data = {"period": "2026-Q1", "metrics": {}}

            with patch(
                "apps.backend.domain.common.pdf_service.anyio.to_thread.run_sync", AsyncMock()
            ):
                result = await service.generate_analytics_report(analytics_data)

                assert result is not None


# ============================================================================
# E. PDF EXPORT SERVICE - ERROR HANDLING
# ============================================================================


class TestPDFServiceErrorHandling:
    """CRITICAL: Must handle errors gracefully."""

    @pytest.mark.asyncio
    async def test_handles_generation_error(self):
        """
        BEHAVIOR_ID: PDF_015
        BEHAVIOR: Must handle PDF generation errors.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=True)
            service = PDFExportService()

            with patch(
                "apps.backend.domain.common.pdf_service.anyio.to_thread.run_sync",
                side_effect=Exception("PDF Error"),
            ):
                with patch("apps.backend.domain.common.pdf_service.logger") as mock_logger:
                    result = await service.generate_campaign_report([])

                    assert result is None
                    mock_logger.error.assert_called_once()

    @pytest.mark.asyncio
    async def test_handles_analytics_error(self):
        """
        BEHAVIOR_ID: PDF_016
        BEHAVIOR: Must handle analytics PDF errors.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=True)
            service = PDFExportService()

            with patch(
                "apps.backend.domain.common.pdf_service.anyio.to_thread.run_sync",
                side_effect=Exception("PDF Error"),
            ):
                with patch("apps.backend.domain.common.pdf_service.logger") as mock_logger:
                    result = await service.generate_analytics_report({})

                    assert result is None
                    mock_logger.error.assert_called_once()

    @pytest.mark.asyncio
    async def test_handles_unicode_error(self):
        """
        BEHAVIOR_ID: PDF_017
        BEHAVIOR: Must handle unicode encoding issues.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=True)
            service = PDFExportService()

            campaigns = [{"city": "मुंबई", "festival": "दीवाली"}]  # Hindi text

            with patch(
                "apps.backend.domain.common.pdf_service.anyio.to_thread.run_sync", AsyncMock()
            ):
                result = await service.generate_campaign_report(campaigns)

                assert result is not None


# ============================================================================
# F. PDF EXPORT SERVICE - STYLE CREATION
# ============================================================================


class TestPDFStyleCreation:
    """HIGH: Must create PDF styles correctly."""

    def test_creates_styles_with_font_fallback(self):
        """
        BEHAVIOR_ID: PDF_018
        BEHAVIOR: Must create styles with font fallback.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=True)
            service = PDFExportService()

            # Test with DejaVuSans available
            # TTFont is imported inside _create_styles method, so we use create=True
            with patch("apps.backend.domain.common.pdf_service.TTFont", create=True) as mock_ttfont:
                mock_ttfont.side_effect = Exception("Font not found")  # Force fallback
                styles, title_style, heading_style, unicode_normal = service._create_styles()

                assert styles is not None
                assert title_style is not None

    def test_creates_unicode_capable_styles(self):
        """
        BEHAVIOR_ID: PDF_019
        BEHAVIOR: Must create unicode-capable styles.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=True)
            service = PDFExportService()

            styles, title_style, heading_style, unicode_normal = service._create_styles()

            assert unicode_normal is not None
            assert hasattr(unicode_normal, "fontName")


# ============================================================================
# G. PDF EXPORT SERVICE - TABLE FORMATTING
# ============================================================================


class TestPDFTableFormatting:
    """HIGH: Must format tables correctly."""

    @pytest.mark.asyncio
    async def test_includes_summary_table(self, test_city_mumbai):
        """
        BEHAVIOR_ID: PDF_020
        BEHAVIOR: Must include summary table in campaign report.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=True)
            service = PDFExportService()

            campaigns = [{"city": test_city_mumbai, "expected_roi": 2.5}]

            with patch(
                "apps.backend.domain.common.pdf_service.anyio.to_thread.run_sync", AsyncMock()
            ) as mock_build:
                with patch("apps.backend.domain.common.pdf_service.Table") as mock_table:
                    await service.generate_campaign_report(campaigns)

                    # Should create tables
                    assert mock_table.called

    @pytest.mark.asyncio
    async def test_includes_campaign_details_table(self, test_city_mumbai):
        """
        BEHAVIOR_ID: PDF_021
        BEHAVIOR: Must include campaign details table.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=True)
            service = PDFExportService()

            campaigns = [
                {
                    "city": test_city_mumbai,
                    "festival": "diwali",
                    "business_type": "retail",
                    "expected_roi": 2.5,
                    "cultural_score": 0.8,
                }
            ]

            with patch(
                "apps.backend.domain.common.pdf_service.anyio.to_thread.run_sync", AsyncMock()
            ):
                with patch("apps.backend.domain.common.pdf_service.Table") as mock_table:
                    await service.generate_campaign_report(campaigns)

                    assert mock_table.called


# ============================================================================
# H. GLOBAL INSTANCE
# ============================================================================


class TestGlobalPDFService:
    """HIGH: Global instance must be available."""

    def test_get_pdf_service_singleton(self):
        """
        BEHAVIOR_ID: PDF_022
        BEHAVIOR: Must return singleton instance.
        """
        service1 = get_pdf_service()
        service2 = get_pdf_service()
        assert service1 is service2

    def test_global_service_initialized(self):
        """
        BEHAVIOR_ID: PDF_023
        BEHAVIOR: Global service must be initialized.
        """
        service = get_pdf_service()
        assert service is not None
        assert isinstance(service, PDFExportService)


# ============================================================================
# I. CONTRACT TESTS
# ============================================================================


class TestContractCompliance:
    """API contract stability."""

    @pytest.mark.asyncio
    async def test_generate_campaign_report_returns_optional_bytes(self):
        """
        BEHAVIOR_ID: PDF_024
        BEHAVIOR: generate_campaign_report must return Optional[bytes].
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=True)
            service = PDFExportService()

            with patch(
                "apps.backend.domain.common.pdf_service.anyio.to_thread.run_sync", AsyncMock()
            ):
                result = await service.generate_campaign_report([])
                assert result is None or isinstance(result, bytes)

    @pytest.mark.asyncio
    async def test_generate_analytics_report_returns_optional_bytes(self):
        """
        BEHAVIOR_ID: PDF_025
        BEHAVIOR: generate_analytics_report must return Optional[bytes].
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=True)
            service = PDFExportService()

            with patch(
                "apps.backend.domain.common.pdf_service.anyio.to_thread.run_sync", AsyncMock()
            ):
                result = await service.generate_analytics_report({})
                assert result is None or isinstance(result, bytes)

    def test_create_styles_returns_tuple(self):
        """
        BEHAVIOR_ID: PDF_026
        BEHAVIOR: _create_styles must return tuple.
        """
        with patch("apps.backend.domain.common.pdf_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(enable_pdf_export=True)
            service = PDFExportService()

            result = service._create_styles()
            assert isinstance(result, tuple)
            assert len(result) == 4

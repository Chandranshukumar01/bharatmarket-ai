"""PDF Export Service
Generate PDF reports for campaigns and analytics
Uses ReportLab for PDF generation.
"""

import io
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

import anyio
from reportlab.lib import colors  # type: ignore
from reportlab.lib.pagesizes import A4  # type: ignore
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # type: ignore
from reportlab.lib.units import inch  # type: ignore
from reportlab.platypus import (  # type: ignore
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from backend.core.config.settings import get_settings

logger = logging.getLogger(__name__)


class PDFExportService:
    """PDF export service for BharatMarket AI."""

    def __init__(self):
        self.settings = get_settings()
        self.enabled = self.settings.enable_pdf_export

    def _create_styles(self):
        """Create PDF styles with Unicode font support for Indian languages."""
        styles = getSampleStyleSheet()
        
        # Use Unicode-capable font for Indian language support
        # Try to use DejaVuSans if available, fallback to Helvetica
        try:
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
            # Register a Unicode font if available
            pdfmetrics.registerFont(TTFont('DejaVuSans', 'DejaVuSans.ttf'))
            base_font = 'DejaVuSans'
        except:
            base_font = 'Helvetica'  # Fallback
        
        title_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Heading1"],
            fontSize=24,
            spaceAfter=30,
            textColor=colors.HexColor("#6366f1"),
            fontName=base_font,
        )
        heading_style = ParagraphStyle(
            "CustomHeading",
            parent=styles["Heading2"],
            fontSize=14,
            spaceAfter=12,
            textColor=colors.HexColor("#374151"),
            fontName=base_font,
        )
        # Create a custom Unicode-capable normal style
        unicode_normal = ParagraphStyle(
            "UnicodeNormal",
            parent=styles["Normal"],
            fontName=base_font,
        )
        
        # Add to stylesheet
        styles.add(unicode_normal)
        
        return styles, title_style, heading_style, unicode_normal

    async def generate_campaign_report(
        self,
        campaigns: List[Dict[str, Any]],
        progress_callback: Optional[callable] = None,
    ) -> Optional[bytes]:
        """Generate PDF report for campaigns.

        Args:
            campaigns: List of campaign data dictionaries
            progress_callback: Optional callback function(progress_pct: int) for reporting

        Returns:
            PDF bytes or None if generation failed
        """
        if not self.enabled:
            logger.info("PDF export disabled")
            return None

        try:
            if progress_callback:
                progress_callback(10)  # Starting

            buffer = io.BytesIO()
            doc = SimpleDocTemplate(
                buffer,
                pagesize=A4,
                rightMargin=72,
                leftMargin=72,
                topMargin=72,
                bottomMargin=18,
            )

            styles, title_style, heading_style, unicode_normal = self._create_styles()
            story = []

            if progress_callback:
                progress_callback(20)  # Styles created

            # Title
            story.append(Paragraph("BharatMarket AI - Campaign Report", title_style))
            story.append(Spacer(1, 0.2 * inch))

            # Generated date
            story.append(
                Paragraph(
                    f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
                    unicode_normal,
                )
            )
            story.append(Spacer(1, 0.3 * inch))

            if progress_callback:
                progress_callback(30)  # Header complete

            # Summary stats
            story.append(Paragraph("Summary", heading_style))
            total_campaigns = len(campaigns)
            avg_roi = (
                sum(c.get("expected_roi", 0) for c in campaigns) / total_campaigns
                if campaigns
                else 0
            )

            summary_data = [
                ["Metric", "Value"],
                ["Total Campaigns", str(total_campaigns)],
                ["Average ROI", f"{avg_roi:.2f}x"],
                ["Report Date", datetime.now().strftime("%Y-%m-%d")],
            ]

            summary_table = Table(summary_data, colWidths=[3 * inch, 2 * inch])
            summary_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#6366f1")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, 0), 12),
                        ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                        ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f3f4f6")),
                        ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#d1d5db")),
                    ]
                )
            )
            story.append(summary_table)
            story.append(Spacer(1, 0.3 * inch))

            if progress_callback:
                progress_callback(50)  # Summary complete

            # Campaign details
            if campaigns:
                story.append(Paragraph("Campaign Details", heading_style))

                table_data = [["City", "Festival", "Business", "ROI", "Cultural Score"]]
                for i, campaign in enumerate(campaigns[:50]):  # Limit to 50 campaigns
                    table_data.append(
                        [
                            campaign.get("city", "N/A").title(),
                            campaign.get("festival", "N/A").replace("_", " ").title(),
                            campaign.get("business_type", "N/A").title(),
                            f"{campaign.get('expected_roi', 0):.2f}x",
                            f"{campaign.get('cultural_score', 0):.0%}",
                        ]
                    )
                    # Report progress every 10 campaigns
                    if progress_callback and i % 10 == 0 and i > 0:
                        progress_pct = 50 + int((i / min(len(campaigns), 50)) * 40)
                        progress_callback(progress_pct)

                campaign_table = Table(table_data, repeatRows=1)
                campaign_table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#6366f1")),
                            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                            ("FONTSIZE", (0, 0), (-1, 0), 10),
                            ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                            (
                                "BACKGROUND",
                                (0, 1),
                                (-1, -1),
                                colors.HexColor("#f9fafb"),
                            ),
                            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e5e7eb")),
                            (
                                "ROWBACKGROUNDS",
                                (0, 1),
                                (-1, -1),
                                [colors.white, colors.HexColor("#f3f4f6")],
                            ),
                        ]
                    )
                )
                story.append(campaign_table)

            # Footer
            story.append(Spacer(1, 0.5 * inch))
            story.append(
                Paragraph(
                    "© 2026 BharatMarket AI - AI-powered hyperlocal marketing",
                    unicode_normal,
                )
            )

            if progress_callback:
                progress_callback(90)  # Building PDF

            await anyio.to_thread.run_sync(doc.build, story)
            pdf = buffer.getvalue()
            buffer.close()

            if progress_callback:
                progress_callback(100)  # Complete

            return pdf

        except Exception as e:
            logger.error(f"PDF generation failed: {e}")
            return None

    async def generate_analytics_report(
        self,
        analytics_data: Dict[str, Any],
        progress_callback: Optional[callable] = None,
    ) -> Optional[bytes]:
        """Generate PDF analytics report.

        Args:
            analytics_data: Analytics data dictionary
            progress_callback: Optional callback function(progress_pct: int) for reporting

        Returns:
            PDF bytes or None if generation failed
        """
        if not self.enabled:
            return None

        try:
            if progress_callback:
                progress_callback(10)

            buffer = io.BytesIO()
            doc = SimpleDocTemplate(buffer, pagesize=A4)

            styles, title_style, heading_style, unicode_normal = self._create_styles()
            story = []

            if progress_callback:
                progress_callback(20)

            story.append(Paragraph("Analytics Report", title_style))
            story.append(Spacer(1, 0.2 * inch))
            story.append(
                Paragraph(
                    f"Period: {analytics_data.get('period', 'N/A')}", unicode_normal
                )
            )
            story.append(Spacer(1, 0.3 * inch))

            if progress_callback:
                progress_callback(40)

            # Key metrics
            story.append(Paragraph("Key Metrics", heading_style))
            metrics = analytics_data.get("metrics", {})

            metrics_data = [["Metric", "Value"]]
            for key, value in metrics.items():
                metrics_data.append([key.replace("_", " ").title(), str(value)])

            if len(metrics_data) > 1:
                metrics_table = Table(metrics_data, colWidths=[3 * inch, 2 * inch])
                metrics_table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#6366f1")),
                            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                            ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                        ]
                    )
                )
                story.append(metrics_table)

            if progress_callback:
                progress_callback(80)

            await anyio.to_thread.run_sync(doc.build, story)
            pdf = buffer.getvalue()
            buffer.close()

            if progress_callback:
                progress_callback(100)

            return pdf

        except Exception as e:
            logger.error(f"Analytics PDF failed: {e}")
            return None


_pdf_service: Optional[PDFExportService] = None


def get_pdf_service() -> PDFExportService:
    """Get PDF export service instance."""
    global _pdf_service
    if _pdf_service is None:
        _pdf_service = PDFExportService()
    return _pdf_service

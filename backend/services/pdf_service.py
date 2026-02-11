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

from config.settings import get_settings

logger = logging.getLogger(__name__)


class PDFExportService:
    """PDF export service for BharatMarket AI."""

    def __init__(self):
        self.settings = get_settings()
        self.enabled = self.settings.enable_pdf_export

    def _create_styles(self):
        """Create PDF styles."""
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Heading1"],
            fontSize=24,
            spaceAfter=30,
            textColor=colors.HexColor("#6366f1"),
        )
        heading_style = ParagraphStyle(
            "CustomHeading",
            parent=styles["Heading2"],
            fontSize=14,
            spaceAfter=12,
            textColor=colors.HexColor("#374151"),
        )
        return styles, title_style, heading_style

    async def generate_campaign_report(
        self, campaigns: List[Dict[str, Any]]
    ) -> Optional[bytes]:
        """Generate PDF report for campaigns."""
        if not self.enabled:
            logger.info("PDF export disabled")
            return None

        try:
            buffer = io.BytesIO()
            doc = SimpleDocTemplate(
                buffer,
                pagesize=A4,
                rightMargin=72,
                leftMargin=72,
                topMargin=72,
                bottomMargin=18,
            )

            styles, title_style, heading_style = self._create_styles()
            story = []

            # Title
            story.append(Paragraph("BharatMarket AI - Campaign Report", title_style))
            story.append(Spacer(1, 0.2 * inch))

            # Generated date
            story.append(
                Paragraph(
                    f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
                    styles["Normal"],
                )
            )
            story.append(Spacer(1, 0.3 * inch))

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

            # Campaign details
            if campaigns:
                story.append(Paragraph("Campaign Details", heading_style))

                table_data = [["City", "Festival", "Business", "ROI", "Cultural Score"]]
                for campaign in campaigns[:50]:  # Limit to 50 campaigns
                    table_data.append(
                        [
                            campaign.get("city", "N/A").title(),
                            campaign.get("festival", "N/A").replace("_", " ").title(),
                            campaign.get("business_type", "N/A").title(),
                            f"{campaign.get('expected_roi', 0):.2f}x",
                            f"{campaign.get('cultural_score', 0):.0%}",
                        ]
                    )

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
                    styles["Normal"],
                )
            )

            await anyio.to_thread.run_sync(doc.build, story)
            pdf = buffer.getvalue()
            buffer.close()

            return pdf

        except Exception as e:
            logger.error(f"PDF generation failed: {e}")
            return None

    async def generate_analytics_report(
        self, analytics_data: Dict[str, Any]
    ) -> Optional[bytes]:
        """Generate PDF analytics report."""
        if not self.enabled:
            return None

        try:
            buffer = io.BytesIO()
            doc = SimpleDocTemplate(buffer, pagesize=A4)

            styles, title_style, heading_style = self._create_styles()
            story = []

            story.append(Paragraph("Analytics Report", title_style))
            story.append(Spacer(1, 0.2 * inch))
            story.append(
                Paragraph(
                    f"Period: {analytics_data.get('period', 'N/A')}", styles["Normal"]
                )
            )
            story.append(Spacer(1, 0.3 * inch))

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

            await anyio.to_thread.run_sync(doc.build, story)
            pdf = buffer.getvalue()
            buffer.close()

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

"""
PDF Export API Routes
Endpoints for generating and downloading PDF reports
"""

from fastapi import APIRouter, HTTPException, status, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from datetime import datetime
import io

from backend.services.pdf_service import get_pdf_service, PDFExportService

router = APIRouter(prefix="/pdf", tags=["PDF Export"])


class CampaignReportRequest(BaseModel):
    campaigns: List[Dict[str, Any]]


class AnalyticsReportRequest(BaseModel):
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    metrics: Optional[Dict[str, Any]] = None


class PDFStatusResponse(BaseModel):
    enabled: bool


@router.post("/campaigns/report")
async def generate_campaign_pdf_report(
    request: CampaignReportRequest,
    pdf_service: PDFExportService = Depends(get_pdf_service)
):
    """Generate PDF report for campaigns"""
    pdf_bytes = await pdf_service.generate_campaign_report(request.campaigns)
    
    if pdf_bytes is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="PDF export service unavailable or disabled"
        )
    
    filename = f"campaign-report-{datetime.now().strftime('%Y%m%d-%H%M%S')}.pdf"
    
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename={filename}"
        }
    )


@router.get("/campaigns/download")
async def download_sample_campaign_report(
    pdf_service: PDFExportService = Depends(get_pdf_service)
):
    """Download a sample campaign PDF report"""
    sample_campaigns = [
        {
            "city": "Mumbai",
            "festival": "Diwali",
            "business_type": "Retail",
            "expected_roi": 2.5,
            "cultural_score": 8.5,
            "created_at": datetime.now().isoformat()
        },
        {
            "city": "Delhi",
            "festival": "Holi",
            "business_type": "Fashion",
            "expected_roi": 3.0,
            "cultural_score": 9.0,
            "created_at": datetime.now().isoformat()
        }
    ]
    
    pdf_bytes = await pdf_service.generate_campaign_report(sample_campaigns)
    
    if pdf_bytes is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="PDF export service unavailable or disabled"
        )
    
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={
            "Content-Disposition": "attachment; filename=sample-campaign-report.pdf"
        }
    )


@router.get("/status")
async def get_pdf_service_status(
    pdf_service: PDFExportService = Depends(get_pdf_service)
):
    """Check PDF export service status"""
    return PDFStatusResponse(enabled=pdf_service.enabled)

"""
Tests for PDF Export Service
"""

import pytest
from unittest.mock import patch, MagicMock

from backend.services.pdf_service import PDFExportService, get_pdf_service


@pytest.fixture
def pdf_service():
    return PDFExportService()


class TestPDFExportService:
    
    def test_pdf_service_initialization(self, pdf_service):
        assert pdf_service is not None
        assert hasattr(pdf_service, 'enabled')
        assert hasattr(pdf_service, 'generate_campaign_report')
    
    @pytest.mark.asyncio
    async def test_generate_campaign_report_disabled(self, pdf_service):
        """Test PDF generation skipped when disabled"""
        pdf_service.enabled = False
        
        result = await pdf_service.generate_campaign_report(campaigns=[])
        
        assert result is None
    
    @pytest.mark.asyncio
    async def test_generate_campaign_report_empty(self, pdf_service):
        """Test PDF generation with empty campaigns"""
        pdf_service.enabled = True
        
        with patch('backend.services.pdf_service.SimpleDocTemplate') as mock_doc:
            mock_buffer = MagicMock()
            mock_buffer.getvalue.return_value = b"fake_pdf_content"
            mock_doc.return_value = MagicMock()
            
            result = await pdf_service.generate_campaign_report(campaigns=[])
            
            assert result is not None
    
    @pytest.mark.asyncio
    async def test_generate_campaign_report_with_data(self, pdf_service):
        """Test PDF generation with campaign data"""
        pdf_service.enabled = True
        
        campaigns = [
            {
                "city": "jaipur",
                "festival": "diwali_2024",
                "business_type": "jewelry",
                "expected_roi": 2.5,
                "cultural_score": 0.95
            },
            {
                "city": "mumbai",
                "festival": "ganesh_chaturthi",
                "business_type": "textiles",
                "expected_roi": 1.8,
                "cultural_score": 0.88
            }
        ]
        
        with patch('backend.services.pdf_service.SimpleDocTemplate') as mock_doc:
            mock_doc.return_value = MagicMock()
            
            result = await pdf_service.generate_campaign_report(campaigns=campaigns)
            
            assert result is not None
    
    @pytest.mark.asyncio
    async def test_generate_analytics_report_disabled(self, pdf_service):
        """Test analytics PDF skipped when disabled"""
        pdf_service.enabled = False
        
        result = await pdf_service.generate_analytics_report(analytics_data={})
        
        assert result is None
    
    @pytest.mark.asyncio
    async def test_generate_analytics_report_with_metrics(self, pdf_service):
        """Test analytics PDF with metrics"""
        pdf_service.enabled = True
        
        analytics_data = {
            "period": "2024-Q1",
            "metrics": {
                "total_campaigns": 50,
                "avg_roi": 2.3,
                "conversion_rate": 0.15
            }
        }
        
        with patch('backend.services.pdf_service.SimpleDocTemplate') as mock_doc:
            mock_doc.return_value = MagicMock()
            
            result = await pdf_service.generate_analytics_report(analytics_data=analytics_data)
            
            assert result is not None
    
    @pytest.mark.asyncio
    async def test_generate_campaign_report_exception(self, pdf_service):
        """Test PDF generation handles exceptions"""
        pdf_service.enabled = True
        
        with patch('backend.services.pdf_service.SimpleDocTemplate', side_effect=Exception("PDF Error")):
            result = await pdf_service.generate_campaign_report(campaigns=[])
            
            assert result is None
    
    def test_create_styles(self, pdf_service):
        """Test PDF styles creation"""
        styles, title_style, heading_style = pdf_service._create_styles()
        
        assert styles is not None
        assert title_style is not None
        assert heading_style is not None
    
    def test_get_pdf_service_singleton(self):
        """Test that get_pdf_service returns singleton"""
        service1 = get_pdf_service()
        service2 = get_pdf_service()
        assert service1 is service2

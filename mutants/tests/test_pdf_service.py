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
    
    @pytest.mark.asyncio
    async def test_generate_analytics_report_exception(self, pdf_service):
        """Test analytics PDF exception handling (lines 295-297)."""
        pdf_service.enabled = True
        
        with patch('backend.services.pdf_service.SimpleDocTemplate', side_effect=Exception("PDF Error")):
            result = await pdf_service.generate_analytics_report(analytics_data={})
            
            assert result is None
    
    @pytest.mark.asyncio
    async def test_generate_analytics_report_empty_metrics(self, pdf_service):
        """Test analytics PDF with empty metrics (line 269-281)."""
        pdf_service.enabled = True
        
        analytics_data = {
            "period": "2024-Q1",
            "metrics": {}  # Empty metrics - should skip table
        }
        
        with patch('backend.services.pdf_service.SimpleDocTemplate') as mock_doc:
            mock_doc.return_value = MagicMock()
            
            result = await pdf_service.generate_analytics_report(analytics_data=analytics_data)
            
            assert result is not None
    
    def test_create_styles(self, pdf_service):
        """Test _create_styles returns correct tuple structure."""
        result = pdf_service._create_styles()
        
        # Should return 4 items: styles, title_style, heading_style, unicode_normal
        assert len(result) == 4
        styles, title_style, heading_style, unicode_normal = result
        
        # Verify each style has expected attributes
        assert hasattr(title_style, 'fontSize')
        assert hasattr(heading_style, 'fontSize')
        assert hasattr(unicode_normal, 'fontName')
    
    @pytest.mark.asyncio
    async def test_generate_campaign_report_with_progress_callback(self, pdf_service):
        """Test campaign PDF with progress callback (lines 74-75, 91, 107, 144, 163-164, 204, 211)."""
        pdf_service.enabled = True
        progress_calls = []
        
        def progress_callback(pct):
            progress_calls.append(pct)
        
        campaigns = [
            {"city": "jaipur", "festival": "diwali", "business_type": "jewelry", "expected_roi": 2.5, "cultural_score": 0.95}
            for _ in range(25)  # Enough to trigger progress updates
        ]
        
        with patch('backend.services.pdf_service.SimpleDocTemplate') as mock_doc:
            mock_doc.return_value = MagicMock()
            
            result = await pdf_service.generate_campaign_report(
                campaigns=campaigns,
                progress_callback=progress_callback
            )
            
            assert result is not None
            assert len(progress_calls) > 0
            assert 100 in progress_calls  # Complete
    
    @pytest.mark.asyncio
    async def test_generate_analytics_report_with_progress_callback(self, pdf_service):
        """Test analytics PDF with progress callback (lines 238, 247, 259, 284, 291)."""
        pdf_service.enabled = True
        progress_calls = []
        
        def progress_callback(pct):
            progress_calls.append(pct)
        
        analytics_data = {
            "period": "2024-Q1",
            "metrics": {"total_campaigns": 50, "avg_roi": 2.3}
        }
        
        with patch('backend.services.pdf_service.SimpleDocTemplate') as mock_doc:
            mock_doc.return_value = MagicMock()
            
            result = await pdf_service.generate_analytics_report(
                analytics_data=analytics_data,
                progress_callback=progress_callback
            )
            
            assert result is not None
            assert len(progress_calls) > 0
            assert progress_calls[0] == 10  # Started
    
    @pytest.mark.asyncio
    async def test_generate_analytics_report_exception(self, pdf_service):
        """Test analytics PDF exception handling (lines 295-297)."""
        pdf_service.enabled = True
        
        with patch('backend.services.pdf_service.SimpleDocTemplate', side_effect=Exception("PDF Error")):
            result = await pdf_service.generate_analytics_report(analytics_data={})
            
            assert result is None
    
    @pytest.mark.asyncio
    async def test_generate_analytics_report_empty_metrics(self, pdf_service):
        """Test analytics PDF with empty metrics (line 269-281)."""
        pdf_service.enabled = True
        
        analytics_data = {
            "period": "2024-Q1",
            "metrics": {}  # Empty metrics - should skip table
        }
        
        with patch('backend.services.pdf_service.SimpleDocTemplate') as mock_doc:
            mock_doc.return_value = MagicMock()
            
            result = await pdf_service.generate_analytics_report(analytics_data=analytics_data)
            
            assert result is not None
    
    def test_get_pdf_service_singleton_creates_instance(self, pdf_service):
        """Test that get_pdf_service creates and returns singleton (lines 305-308)."""
        # Reset global to test creation
        import backend.services.pdf_service as pdf_module
        original = pdf_module._pdf_service
        
        try:
            pdf_module._pdf_service = None
            service1 = get_pdf_service()
            assert service1 is not None
            
            service2 = get_pdf_service()
            assert service1 is service2
        finally:
            # Restore original
            pdf_module._pdf_service = original

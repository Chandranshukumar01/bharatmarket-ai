"""Integration tests for Database Models - Phase 5 Coverage Boost.

Tests model instantiation and attributes for SQLAlchemy models.
"""

import pytest
from datetime import datetime, timedelta
import os

# Skip integration tests unless explicitly enabled
pytestmark = pytest.mark.skipif(
    os.getenv("RUN_INTEGRATION_TESTS") != "1",
    reason="Integration tests require CI environment or RUN_INTEGRATION_TESTS=1"
)


@pytest.mark.integration
class TestBusinessModel:
    """Integration tests for Business model."""
    
    def test_business_creation(self):
        """Test Business model instantiation."""
        from backend.core.db.models import Business
        
        business = Business(name="Test Business")
        
        assert business.name == "Test Business"
        # id is None until saved to database
        assert hasattr(business, 'id')
    
    def test_business_has_required_attributes(self):
        """Test Business model has required attributes."""
        from backend.core.db.models import Business
        
        business = Business(name="Test")
        
        assert hasattr(business, 'id')
        assert hasattr(business, 'name')
        assert hasattr(business, 'created_at')


@pytest.mark.integration
class TestCustomerModel:
    """Integration tests for Customer model."""
    
    def test_customer_creation(self):
        """Test Customer model instantiation."""
        from backend.core.db.models import Customer
        
        customer = Customer(
            name="John Doe",
            email="john@example.com",
            phone="+1234567890",
            city_tier=1,
            preferred_language="en"
        )
        
        assert customer.name == "John Doe"
        assert customer.email == "john@example.com"
        assert customer.phone == "+1234567890"
        assert customer.city_tier == 1
        assert customer.preferred_language == "en"
    
    def test_customer_defaults(self):
        """Test Customer model default values."""
        from backend.core.db.models import Customer
        
        customer = Customer(name="Test")
        
        # Default values are None until database insert
        assert hasattr(customer, 'total_orders')
        assert hasattr(customer, 'total_revenue')
        assert hasattr(customer, 'avg_order_value')
        assert hasattr(customer, 'discount_usage_rate')


@pytest.mark.integration
class TestOrderModel:
    """Integration tests for Order model."""
    
    def test_order_creation(self):
        """Test Order model instantiation."""
        from backend.core.db.models import Order
        
        order = Order(
            amount=100.50,
            discount_amount=10.00
        )
        
        assert order.amount == 100.50
        assert order.discount_amount == 10.00
    
    def test_order_timestamps(self):
        """Test Order model has timestamp fields."""
        from backend.core.db.models import Order
        
        order = Order(amount=50.0)
        
        assert hasattr(order, 'created_at')


@pytest.mark.integration
class TestCampaignRunModel:
    """Integration tests for CampaignRun model."""
    
    def test_campaign_run_creation(self):
        """Test CampaignRun model instantiation."""
        from backend.core.db.models import CampaignRun
        
        campaign = CampaignRun(
            city="delhi",
            festival="diwali",
            business_type="retail",
            language="en",
            budget=5000.0,
            message="Test campaign message",
            cultural_score=0.85,
            expected_roi=2.5
        )
        
        assert campaign.city == "delhi"
        assert campaign.festival == "diwali"
        assert campaign.business_type == "retail"
        assert campaign.language == "en"
        assert campaign.budget == 5000.0
        assert campaign.message == "Test campaign message"
    
    def test_campaign_run_has_relationships(self):
        """Test CampaignRun has relationship fields."""
        from backend.core.db.models import CampaignRun
        
        campaign = CampaignRun(city="mumbai", festival="holi")
        
        assert hasattr(campaign, 'outcomes')
        assert hasattr(campaign, 'id')


@pytest.mark.integration
class TestCustomerSegmentModel:
    """Integration tests for CustomerSegment model."""
    
    def test_segment_creation(self):
        """Test CustomerSegment model instantiation."""
        from backend.core.db.models import CustomerSegment
        
        segment = CustomerSegment(
            name="High Value Customers",
            description="Customers with high LTV",
            segment_type="auto",
            criteria={"min_ltv": 1000}
        )
        
        assert segment.name == "High Value Customers"
        assert segment.description == "Customers with high LTV"
        assert segment.segment_type == "auto"
        # is_active is None until database insert
        assert hasattr(segment, 'is_active')
    
    def test_segment_analytics_fields(self):
        """Test CustomerSegment has analytics fields."""
        from backend.core.db.models import CustomerSegment
        
        segment = CustomerSegment(name="Test")
        
        assert hasattr(segment, 'total_campaigns_sent')
        assert hasattr(segment, 'avg_open_rate')
        assert hasattr(segment, 'avg_click_rate')
        assert hasattr(segment, 'avg_conversion_rate')


@pytest.mark.integration
class TestABTestModel:
    """Integration tests for ABTest model."""
    
    def test_abtest_creation(self):
        """Test ABTest model instantiation."""
        from backend.core.db.models import ABTest
        
        abtest = ABTest(
            name="Headline Test",
            status="active"
        )
        
        assert abtest.name == "Headline Test"
        assert abtest.status == "active"
    
    def test_abtest_fields(self):
        """Test ABTest has required fields."""
        from backend.core.db.models import ABTest
        
        abtest = ABTest(name="Test")
        
        assert hasattr(abtest, 'winner_variant_id')
        assert hasattr(abtest, 'status')
        assert hasattr(abtest, 'created_at')


@pytest.mark.integration
class TestPromptTestResultModel:
    """Integration tests for PromptTestResult model."""
    
    def test_prompt_result_creation(self):
        """Test PromptTestResult model instantiation."""
        from backend.core.db.models import PromptTestResult
        
        result = PromptTestResult(
            campaign_run_id=1,
            variant_name="variant_a",
            roas=2.5,
            conversion_rate=0.15,
            ctr=0.25,
            business_type="retail",
            city="delhi"
        )
        
        assert result.campaign_run_id == 1
        assert result.variant_name == "variant_a"
        assert result.roas == 2.5
        assert result.conversion_rate == 0.15
        assert result.ctr == 0.25


@pytest.mark.integration
class TestForecastPredictionModel:
    """Integration tests for ForecastPrediction model."""
    
    def test_forecast_prediction_creation(self):
        """Test ForecastPrediction model instantiation."""
        from backend.core.db.models import ForecastPrediction
        
        forecast = ForecastPrediction(
            city="delhi",
            business_type="retail",
            metric="revenue",
            forecast_values=[150.0, 160.0, 170.0],
            forecast_dates=["2024-01-01", "2024-01-02", "2024-01-03"],
            calibration_applied=True
        )
        
        assert forecast.city == "delhi"
        assert forecast.business_type == "retail"
        assert forecast.metric == "revenue"
        assert forecast.calibration_applied is True


@pytest.mark.integration
class TestGrievanceTicketModel:
    """Integration tests for GrievanceTicket model."""
    
    def test_grievance_ticket_creation(self):
        """Test GrievanceTicket model instantiation."""
        from backend.core.db.models import GrievanceTicket
        from datetime import datetime, timedelta
        
        ticket = GrievanceTicket(
            id="GRV-20240101-0001",
            user_id="user_123",
            category="data_correction",
            description="Please update my email",
            status="OPEN",
            sla_deadline=datetime.utcnow() + timedelta(days=30)
        )
        
        assert ticket.id == "GRV-20240101-0001"
        assert ticket.user_id == "user_123"
        assert ticket.category == "data_correction"
        assert ticket.status == "OPEN"


@pytest.mark.integration
class TestConsentAuditModel:
    """Integration tests for ConsentAudit model."""
    
    def test_consent_audit_creation(self):
        """Test ConsentAudit model instantiation."""
        from backend.core.db.models import ConsentAudit
        
        audit = ConsentAudit(
            user_id="user_456",
            status="granted",
            purpose="marketing",
            ip_address="192.168.1.1"
        )
        
        assert audit.user_id == "user_456"
        assert audit.status == "granted"
        assert audit.purpose == "marketing"
        assert audit.ip_address == "192.168.1.1"


@pytest.mark.integration
class TestDriftRecordModel:
    """Integration tests for DriftRecord model."""
    
    def test_drift_record_creation(self):
        """Test DriftRecord model instantiation."""
        from backend.core.db.models import DriftRecord
        
        record = DriftRecord(
            predicted=100.0,
            actual=105.0,
            mae_at_time=5.0
        )
        
        assert record.predicted == 100.0
        assert record.actual == 105.0
        assert record.mae_at_time == 5.0
    
    def test_drift_record_fields(self):
        """Test DriftRecord has required fields."""
        from backend.core.db.models import DriftRecord
        
        record = DriftRecord(predicted=100.0, actual=105.0, mae_at_time=5.0)
        
        assert hasattr(record, 'predicted')
        assert hasattr(record, 'actual')
        assert hasattr(record, 'mae_at_time')
        assert hasattr(record, 'created_at')

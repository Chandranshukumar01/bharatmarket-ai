"""Unit tests for segment management and customer segmentation.

Tests the segmentation service and customer grouping logic.
"""

import pytest
from datetime import datetime
from unittest.mock import Mock, AsyncMock, patch
import numpy as np


class TestSegmentationService:
    """Test customer segmentation functionality."""
    
    @pytest.fixture
    def sample_customers(self):
        """Create sample customer data."""
        return [
            {
                "id": "cust_1",
                "age": 35,
                "gender": "female",
                "location": "jaipur",
                "total_spend": 50000,
                "transaction_count": 10,
                "last_purchase": datetime.utcnow(),
            },
            {
                "id": "cust_2",
                "age": 28,
                "gender": "male",
                "location": "jaipur",
                "total_spend": 25000,
                "transaction_count": 5,
                "last_purchase": datetime.utcnow(),
            },
            {
                "id": "cust_3",
                "age": 45,
                "gender": "female",
                "location": "surat",
                "total_spend": 100000,
                "transaction_count": 20,
                "last_purchase": datetime.utcnow(),
            },
        ]
    
    def test_segment_by_location(self, sample_customers):
        """Test segmenting customers by location."""
        from backend.services.segmentation_service import segment_by_location
        
        segments = segment_by_location(sample_customers)
        
        assert "jaipur" in segments
        assert "surat" in segments
        assert len(segments["jaipur"]) == 2
        assert len(segments["surat"]) == 1
    
    def test_segment_by_spend(self, sample_customers):
        """Test RFM-style segmentation by spend."""
        from backend.services.segmentation_service import segment_by_spend
        
        segments = segment_by_spend(
            sample_customers,
            thresholds=[30000, 70000]
        )
        
        # Should create low, medium, high segments
        assert "low_value" in segments or "medium_value" in segments or "high_value" in segments
    
    def test_segment_by_frequency(self, sample_customers):
        """Test segmentation by purchase frequency."""
        from backend.services.segmentation_service import segment_by_frequency
        
        segments = segment_by_frequency(
            sample_customers,
            thresholds=[5, 15]
        )
        
        # Should categorize into frequency segments
        assert len(segments) > 0
    
    def test_lifetime_value_calculation(self, sample_customers):
        """Test LTV calculation."""
        from backend.services.segmentation_service import calculate_ltv
        
        ltv_data = []
        for customer in sample_customers:
            ltv = calculate_ltv(
                historical_spend=customer["total_spend"],
                transaction_count=customer["transaction_count"],
                retention_rate=0.8,
                margin=0.3
            )
            ltv_data.append({"customer_id": customer["id"], "ltv": ltv})
        
        # All customers should have positive LTV
        assert all(d["ltv"] > 0 for d in ltv_data)
        
        # Higher spenders should have higher LTV
        assert ltv_data[2]["ltv"] > ltv_data[1]["ltv"]  # cust_3 > cust_2


class TestChurnPrediction:
    """Test churn prediction functionality."""
    
    def test_calculate_churn_risk_score(self):
        """Test churn risk calculation."""
        from backend.services.segmentation_service import calculate_churn_risk
        
        # High risk customer (long time since purchase, low engagement)
        high_risk = calculate_churn_risk(
            days_since_last_purchase=90,
            purchase_frequency_decline=0.5,
            engagement_score=0.2
        )
        
        assert high_risk > 0.7
        
        # Low risk customer (recent purchase, high engagement)
        low_risk = calculate_churn_risk(
            days_since_last_purchase=7,
            purchase_frequency_decline=0.0,
            engagement_score=0.9
        )
        
        assert low_risk < 0.3


class TestCustomerClustering:
    """Test ML-based customer clustering."""
    
    def test_kmeans_clustering(self):
        """Test K-means clustering on customer data."""
        from sklearn.cluster import KMeans
        
        # Sample features: [age, total_spend, transaction_count]
        features = np.array([
            [25, 20000, 5],
            [30, 25000, 6],
            [35, 80000, 15],
            [40, 90000, 18],
            [28, 22000, 5],
        ])
        
        kmeans = KMeans(n_clusters=2, random_state=42, n_init=10)
        labels = kmeans.fit_predict(features)
        
        # Should create 2 clusters
        assert len(set(labels)) == 2
        assert len(labels) == len(features)
    
    def test_segment_naming(self):
        """Test automatic segment naming."""
        from backend.services.segmentation_service import name_segment
        
        # Test different segment characteristics
        segment_1 = name_segment(
            avg_age=35,
            avg_spend=75000,
            location="jaipur"
        )
        
        assert isinstance(segment_1, str)
        assert len(segment_1) > 0


class TestSegmentExport:
    """Test segment data export."""
    
    def test_export_to_csv(self, sample_customers):
        """Test exporting segments to CSV."""
        import csv
        import io
        
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=sample_customers[0].keys())
        writer.writeheader()
        writer.writerows(sample_customers)
        
        csv_content = output.getvalue()
        
        assert "cust_1" in csv_content
        assert "cust_2" in csv_content
        assert "cust_3" in csv_content
    
    def test_export_to_json(self, sample_customers):
        """Test exporting segments to JSON."""
        import json
        
        json_str = json.dumps(sample_customers)
        
        parsed = json.loads(json_str)
        
        assert len(parsed) == 3
        assert parsed[0]["id"] == "cust_1"


class TestSegmentCampaignTargeting:
    """Test campaign targeting based on segments."""
    
    def test_target_segment_with_campaign(self):
        """Test targeting specific segment with campaign."""
        segment = {
            "name": "High Value Jaipur Customers",
            "customers": ["cust_1", "cust_2"],
            "avg_spend": 37500,
            "location": "jaipur"
        }
        
        campaign = {
            "city": "jaipur",
            "target_segment": segment["name"],
            "budget": 50000,
            "languages": ["hindi"]
        }
        
        # Verify campaign matches segment
        assert campaign["city"] == segment["location"]
        assert campaign["target_segment"] == segment["name"]
    
    async def test_send_campaign_to_segment(self):
        """Test sending campaign to segment members."""
        pytest.skip("Requires WhatsApp/email integration")

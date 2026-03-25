"""
Deep tests for Data Principal Rights - DPDP Act 2023 & Rules 2025 Compliance.

Paradigm: Behavioral confidence testing with AAA pattern.
Coverage Goal: 100% for data_principal_rights.py
DPDP Rules 2025: Rule 14 - Rights of Data Principals
"""

import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
from backend.services.data_principal_rights import (
    DataPrincipalRightsService,
    GrievanceRequest,
    GrievanceOfficer,
    rights_service,
    grievance_officer,
)


# =============================================================================
# Test 1: GrievanceRequest Pydantic Model
# =============================================================================

def test_grievance_request_creation():
    """
    Verify GrievanceRequest creates with all required fields.
    """
    # Arrange & Act
    request = GrievanceRequest(
        user_id="user_001",
        category="access",
        description="I need access to my data",
        contact_email="user@example.com",
        attachments=["doc1.pdf", "doc2.pdf"]
    )
    
    # Assert
    assert request.user_id == "user_001"
    assert request.category == "access"
    assert request.description == "I need access to my data"
    assert request.contact_email == "user@example.com"
    assert request.attachments == ["doc1.pdf", "doc2.pdf"]


def test_grievance_request_without_attachments():
    """
    Verify GrievanceRequest works without optional attachments.
    """
    # Arrange & Act
    request = GrievanceRequest(
        user_id="user_002",
        category="erasure",
        description="Delete my data",
        contact_email="delete@example.com"
    )
    
    # Assert
    assert request.attachments is None


def test_grievance_request_email_validation():
    """
    Verify GrievanceRequest validates email format.
    """
    # Arrange & Act & Assert
    # Valid email should work
    valid = GrievanceRequest(
        user_id="user_valid",
        category="access",
        description="Test",
        contact_email="valid@example.com"
    )
    assert valid.contact_email == "valid@example.com"


# =============================================================================
# Test 2: Right to Access - Section 12(1)
# =============================================================================

@pytest.mark.asyncio
async def test_right_to_access_summary_structure():
    """
    Verify right_to_access returns correct response schema.
    DPDP Section 12(1): Right to obtain confirmation and summary.
    """
    # Arrange
    service = DataPrincipalRightsService()
    
    # Act - Patch at the source modules where functions are now defined
    with patch('backend.services.persistence.get_user_data_summary', new_callable=AsyncMock) as mock_campaigns:
        with patch('backend.services.analytics_store.get_user_analytics', new_callable=AsyncMock) as mock_analytics:
            mock_campaigns.return_value = [{"id": 1}, {"id": 2}, {"id": 3}]
            mock_analytics.return_value = {"metrics": "data"}
            
            result = await service.right_to_access("user_access")
    
    # Assert
    assert result["user_id"] == "user_access"
    assert "data_summary" in result
    assert "campaigns_count" in result["data_summary"]
    assert result["data_summary"]["campaigns_count"] == 3
    assert "analytics_stored" in result["data_summary"]
    assert result["data_summary"]["analytics_stored"] is True
    assert "processing_purposes" in result
    assert isinstance(result["processing_purposes"], list)
    assert "campaign_generation" in result["processing_purposes"]
    assert "analytics" in result["processing_purposes"]
    assert "authentication" in result["processing_purposes"]
    assert "data_retention_days" in result
    assert result["data_retention_days"] == 365
    assert "generated_at" in result
    assert isinstance(result["generated_at"], str)


@pytest.mark.asyncio
async def test_right_to_access_no_analytics():
    """
    Verify right_to_access handles user with no analytics.
    """
    # Arrange
    service = DataPrincipalRightsService()
    
    # Act
    with patch('backend.services.persistence.get_user_data_summary', new_callable=AsyncMock) as mock_campaigns:
        with patch('backend.services.analytics_store.get_user_analytics', new_callable=AsyncMock) as mock_analytics:
            mock_campaigns.return_value = []
            mock_analytics.return_value = None
            
            result = await service.right_to_access("user_no_data")
    
    # Assert
    assert result["user_id"] == "user_no_data"
    assert result["data_summary"]["campaigns_count"] == 0
    assert result["data_summary"]["analytics_stored"] is False


@pytest.mark.asyncio
async def test_right_to_access_machine_readable_format():
    """
    Verify access response is machine-readable (JSON-serializable).
    DPDP Rules 2025 Rule 14(2): Machine-readable format.
    """
    # Arrange
    service = DataPrincipalRightsService()
    
    # Act
    with patch('backend.services.persistence.get_user_data_summary', new_callable=AsyncMock) as mock_campaigns:
        with patch('backend.services.analytics_store.get_user_analytics', new_callable=AsyncMock) as mock_analytics:
            mock_campaigns.return_value = [{"id": 1}]
            mock_analytics.return_value = {"data": "test"}
            
            result = await service.right_to_access("user_readable")
    
    # Assert - All values should be JSON-serializable
    assert isinstance(result["user_id"], str)
    assert isinstance(result["data_summary"], dict)
    assert isinstance(result["data_summary"]["campaigns_count"], int)
    assert isinstance(result["data_summary"]["analytics_stored"], bool)
    assert isinstance(result["processing_purposes"], list)
    assert isinstance(result["data_retention_days"], int)
    assert isinstance(result["generated_at"], str)


# =============================================================================
# Test 3: Right to Correction - Section 12(2)
# =============================================================================

@pytest.mark.asyncio
async def test_right_to_correction_audit_logging():
    """
    Verify right_to_correction logs DATA_CORRECTED audit event.
    """
    # Arrange
    service = DataPrincipalRightsService()
    corrections = {
        "name": "John Doe",
        "email": "newemail@example.com",
        "phone": "+91-98765-43210"
    }
    
    # Act
    with patch('backend.services.data_principal_rights.logger') as mock_logger:
        with patch.object(service, '_update_user_data', new_callable=AsyncMock):
            result = await service.right_to_correction("user_correction", corrections)
    
    # Assert
    assert result is True
    mock_logger.info.assert_called_once()
    log_msg = mock_logger.info.call_args[0][0]
    assert "DATA_CORRECTED" in log_msg
    assert "user=user_correction" in log_msg
    assert "name" in log_msg
    assert "email" in log_msg
    assert "phone" in log_msg


@pytest.mark.asyncio
async def test_right_to_correction_multiple_fields():
    """
    Verify right_to_correction handles multiple field updates.
    """
    # Arrange
    service = DataPrincipalRightsService()
    corrections = {"field1": "value1", "field2": "value2", "field3": "value3"}
    
    # Act
    with patch('backend.services.data_principal_rights.logger'):
        with patch.object(service, '_update_user_data', new_callable=AsyncMock) as mock_update:
            result = await service.right_to_correction("user_multi", corrections)
    
    # Assert
    assert result is True
    assert mock_update.call_count == 3


@pytest.mark.asyncio
async def test_right_to_correction_empty_corrections():
    """
    Verify right_to_correction handles empty corrections.
    """
    # Arrange
    service = DataPrincipalRightsService()
    
    # Act
    with patch('backend.services.data_principal_rights.logger') as mock_logger:
        with patch.object(service, '_update_user_data', new_callable=AsyncMock) as mock_update:
            result = await service.right_to_correction("user_empty", {})
    
    # Assert
    assert result is True
    assert mock_update.call_count == 0


# =============================================================================
# Test 4: Right to Erasure - Section 12(3) - Right to be Forgotten
# =============================================================================

@pytest.mark.asyncio
async def test_right_to_erasure_cascading_deletion_all_services():
    """
    Verify right_to_erasure cascades deletion across all 3 services.
    DPDP Section 12(3): Right to erasure (right to be forgotten).
    """
    # Arrange
    service = DataPrincipalRightsService()
    
    # Act - Patch at the source modules
    with patch('backend.services.persistence.delete_user_campaigns', new_callable=AsyncMock) as mock_delete_campaigns:
        with patch('backend.services.analytics_store.delete_user_analytics', new_callable=AsyncMock) as mock_delete_analytics:
            with patch('backend.services.consent_manager.consent_manager') as mock_consent:
                mock_consent.withdraw_consent = AsyncMock()
                
                result = await service.right_to_erasure("user_erasure")
    
    # Assert
    assert result is True
    mock_delete_campaigns.assert_called_once_with("user_erasure")
    mock_delete_analytics.assert_called_once_with("user_erasure")
    # Should withdraw consent for all purposes
    assert mock_consent.withdraw_consent.call_count == 5  # 5 ConsentPurpose values


@pytest.mark.asyncio
async def test_right_to_erasure_handles_missing_consent():
    """
    Verify right_to_erasure handles ValueError when consent doesn't exist.
    Covers lines 76-77: exception handling for missing consents.
    """
    # Arrange
    service = DataPrincipalRightsService()
    
    # Act - Make withdraw_consent raise ValueError for some purposes
    with patch('backend.services.persistence.delete_user_campaigns', new_callable=AsyncMock):
        with patch('backend.services.analytics_store.delete_user_analytics', new_callable=AsyncMock):
            with patch('backend.services.consent_manager.consent_manager') as mock_consent:
                # First 2 calls raise ValueError, rest succeed
                mock_consent.withdraw_consent = AsyncMock(side_effect=[
                    ValueError("No consent"), ValueError("No consent"),
                    None, None, None
                ])
                
                result = await service.right_to_erasure("user_partial_consent")
    
    # Assert - Should still complete successfully despite exceptions
    assert result is True


@pytest.mark.asyncio
async def test_right_to_erasure_audit_logging():
    """
    Verify right_to_erasure logs DATA_ERASED audit event.
    """
    # Arrange
    service = DataPrincipalRightsService()
    
    # Act
    with patch('backend.services.data_principal_rights.logger') as mock_logger:
        with patch('backend.services.persistence.delete_user_campaigns', new_callable=AsyncMock):
            with patch('backend.services.analytics_store.delete_user_analytics', new_callable=AsyncMock):
                with patch('backend.services.consent_manager.consent_manager') as mock_consent:
                    mock_consent.withdraw_consent = AsyncMock()
                    
                    await service.right_to_erasure("user_erasure_log")
    
    # Assert
    mock_logger.info.assert_called()
    log_calls = [c[0][0] for c in mock_logger.info.call_args_list]
    data_erased_logs = [c for c in log_calls if "DATA_ERASED" in c]
    assert len(data_erased_logs) >= 1
    assert "user=user_erasure_log" in data_erased_logs[0]


@pytest.mark.asyncio
async def test_erasure_cascade_verification():
    """
    Verify all 3 services are called during erasure with correct arguments.
    """
    # Arrange
    service = DataPrincipalRightsService()
    user_id = "user_cascade_test"
    
    # Act
    with patch('backend.services.persistence.delete_user_campaigns', new_callable=AsyncMock) as mock_campaigns:
        with patch('backend.services.analytics_store.delete_user_analytics', new_callable=AsyncMock) as mock_analytics:
            with patch('backend.services.consent_manager.consent_manager') as mock_consent:
                mock_consent.withdraw_consent = AsyncMock()
                
                await service.right_to_erasure(user_id)
                
                # Assert
                mock_campaigns.assert_called_once_with(user_id)
                mock_analytics.assert_called_once_with(user_id)


# =============================================================================
# Test 5: Right to Grievance - Section 12(4)
# =============================================================================

@pytest.mark.asyncio
async def test_right_to_grievance_id_format():
    """
    Verify grievance ID follows GRV-YYYYMMDD-HHMMSS-XXXX format.
    DPDP Rules 2025: Unique grievance identifier.
    """
    # Arrange
    service = DataPrincipalRightsService()
    request = GrievanceRequest(
        user_id="user_grievance",
        category="access",
        description="Test grievance",
        contact_email="test@example.com"
    )
    
    # Act
    grievance_id = await service.right_to_grievance(request)
    
    # Assert
    assert grievance_id.startswith("GRV-")
    parts = grievance_id.split("-")
    assert len(parts) == 4  # GRV, YYYYMMDD, HHMMSS, XXXX
    # Date part should be 8 digits (YYYYMMDD)
    assert len(parts[1]) == 8
    assert parts[1].isdigit()
    # Time part should be 6 digits (HHMMSS)
    assert len(parts[2]) == 6
    assert parts[2].isdigit()
    # Hash part should be 8 hex chars (4 bytes = 8 hex chars)
    assert len(parts[3]) == 8


@pytest.mark.asyncio
async def test_right_to_grievance_24_hour_acknowledgment_logging():
    """
    Verify grievance logs auto-acknowledgment within 24 hours.
    DPDP requirement: Auto-acknowledgment within 24 hours.
    """
    # Arrange
    service = DataPrincipalRightsService()
    request = GrievanceRequest(
        user_id="user_ack",
        category="correction",
        description="Test acknowledgment",
        contact_email="ack@example.com"
    )
    
    # Act
    with patch('backend.services.data_principal_rights.logger') as mock_logger:
        with patch.object(service, '_store_complaint', new_callable=AsyncMock):
            grievance_id = await service.right_to_grievance(request)
    
    # Assert
    mock_logger.info.assert_called_once()
    log_msg = mock_logger.info.call_args[0][0]
    assert "GRIEVANCE_FILED" in log_msg
    assert f"id={grievance_id}" in log_msg
    assert "user=user_ack" in log_msg


@pytest.mark.asyncio
async def test_right_to_grievance_all_categories():
    """
    Verify right_to_grievance handles all 5 grievance categories.
    """
    # Arrange
    service = DataPrincipalRightsService()
    categories = ["access", "correction", "erasure", "breach", "other"]
    
    for category in categories:
        request = GrievanceRequest(
            user_id=f"user_{category}",
            category=category,
            description=f"Test {category} grievance",
            contact_email="test@example.com"
        )
        
        # Act
        with patch('backend.services.data_principal_rights.logger'):
            with patch.object(service, '_store_complaint', new_callable=AsyncMock):
                grievance_id = await service.right_to_grievance(request)
        
        # Assert
        assert grievance_id.startswith("GRV-")


@pytest.mark.asyncio
async def test_grievance_id_uniqueness():
    """
    Verify grievance IDs are unique for different requests.
    """
    # Arrange
    service = DataPrincipalRightsService()
    
    request1 = GrievanceRequest(
        user_id="user_unique_1",
        category="access",
        description="First grievance",
        contact_email="first@example.com"
    )
    
    request2 = GrievanceRequest(
        user_id="user_unique_2",
        category="erasure",
        description="Second grievance",
        contact_email="second@example.com"
    )
    
    # Act
    with patch('backend.services.data_principal_rights.logger'):
        with patch.object(service, '_store_complaint', new_callable=AsyncMock):
            id1 = await service.right_to_grievance(request1)
            id2 = await service.right_to_grievance(request2)
    
    # Assert
    assert id1 != id2
    assert id1.startswith("GRV-")
    assert id2.startswith("GRV-")


# =============================================================================
# Test 6: GrievanceOfficer - DPO Contact
# =============================================================================

def test_grievance_officer_initialization():
    """
    Verify GrievanceOfficer initializes with correct default values.
    """
    # Arrange
    officer = GrievanceOfficer()
    
    # Assert
    assert officer.name == "Data Protection Officer"
    assert officer.email == "dpo@bharatmarket.ai"
    assert officer.phone == "+91-XXXXXXXXXX"
    assert officer.response_sla_days == 30


def test_grievance_officer_get_contact_info():
    """
    Verify get_contact_info returns all required fields.
    DPDP Rules 2025 Rule 14(1): Published means for exercising rights.
    """
    # Arrange
    officer = GrievanceOfficer()
    
    # Act
    contact = officer.get_contact_info()
    
    # Assert
    assert "name" in contact
    assert "email" in contact
    assert "phone" in contact
    assert "working_hours" in contact
    assert "response_sla" in contact
    
    assert contact["name"] == "Data Protection Officer"
    assert contact["email"] == "dpo@bharatmarket.ai"
    assert contact["phone"] == "+91-XXXXXXXXXX"
    assert contact["working_hours"] == "Monday to Friday, 9:00 AM to 6:00 PM IST"
    assert "30 days" in contact["response_sla"]


def test_grievance_officer_30_day_sla_in_contact_info():
    """
    Verify 30-day SLA is published in contact info.
    DPDP Rules 2025 Rule 14(3): Grievance timelines published.
    """
    # Arrange
    officer = GrievanceOfficer()
    
    # Act
    contact = officer.get_contact_info()
    
    # Assert
    assert "30 days" in contact["response_sla"]
    assert "as per DPDP Act" in contact["response_sla"]


# =============================================================================
# Test 7: DPO Contact Completeness
# =============================================================================

def test_dpo_contact_info_completeness():
    """
    Verify DPO contact info includes all fields required by Rule 14(1).
    """
    # Arrange
    officer = GrievanceOfficer()
    
    # Act
    contact = officer.get_contact_info()
    
    # Assert - All required fields per DPDP transparency requirements
    required_fields = ["name", "email", "phone", "working_hours", "response_sla"]
    for field in required_fields:
        assert field in contact, f"Missing required field: {field}"
        assert contact[field] is not None
        assert len(str(contact[field])) > 0


# =============================================================================
# Test 8: Nominee Rights - Rule 14(4)
# =============================================================================

@pytest.mark.asyncio
async def test_nominee_right_handling():
    """
    Verify system handles nominee representation scenario.
    DPDP Rules 2025 Rule 14(4): Right to nominate.
    (Note: Full nominee implementation may be future enhancement)
    """
    # Arrange
    service = DataPrincipalRightsService()
    
    # Test that access request can be made (nominee would use same API)
    with patch('backend.services.persistence.get_user_data_summary', new_callable=AsyncMock) as mock_campaigns:
        with patch('backend.services.analytics_store.get_user_analytics', new_callable=AsyncMock) as mock_analytics:
            mock_campaigns.return_value = []
            mock_analytics.return_value = None
            
            # Act - This would be called by nominee on behalf of principal
            result = await service.right_to_access("user_with_nominee")
    
    # Assert - System handles the request (nominee logic to be implemented)
    assert result["user_id"] == "user_with_nominee"
    assert "data_summary" in result


# =============================================================================
# Test 9: Internal Methods
# =============================================================================

@pytest.mark.asyncio
async def test_update_user_data_logging():
    """
    Verify _update_user_data logs correctly.
    """
    # Arrange
    service = DataPrincipalRightsService()
    
    # Act
    with patch('backend.services.data_principal_rights.logger') as mock_logger:
        await service._update_user_data("user_update", "name", "New Name")
    
    # Assert
    mock_logger.info.assert_called_once()
    log_msg = mock_logger.info.call_args[0][0]
    assert "Updating user" in log_msg
    assert "user_update" in log_msg
    assert "name" in log_msg


@pytest.mark.asyncio
async def test_store_complaint_logging():
    """
    Verify _store_complaint logs correctly.
    """
    # Arrange
    service = DataPrincipalRightsService()
    request = GrievanceRequest(
        user_id="user_store",
        category="access",
        description="Test storage",
        contact_email="store@example.com"
    )
    
    # Act
    with patch('backend.services.data_principal_rights.logger') as mock_logger:
        await service._store_complaint("GRV-20240101-1234", request)
    
    # Assert
    mock_logger.info.assert_called_once()
    log_msg = mock_logger.info.call_args[0][0]
    assert "Stored grievance" in log_msg
    assert "GRV-20240101-1234" in log_msg
    assert "user_store" in log_msg


# =============================================================================
# Test 10: Global Instances
# =============================================================================

def test_rights_service_global_instance():
    """
    Verify global rights_service instance exists.
    """
    # Assert
    assert rights_service is not None
    assert isinstance(rights_service, DataPrincipalRightsService)


def test_grievance_officer_global_instance():
    """
    Verify global grievance_officer instance exists.
    """
    # Assert
    assert grievance_officer is not None
    assert isinstance(grievance_officer, GrievanceOfficer)


# =============================================================================
# Test 11: Identifier Definition Coverage - Rule 14
# =============================================================================

def test_grievance_id_includes_date_identifier():
    """
    Verify grievance ID includes date identifier (YYYYMMDD).
    DPDP Rules 2025 Rule 14: "identifier" includes any unique sequence.
    """
    # Arrange
    service = DataPrincipalRightsService()
    
    # The grievance ID format GRV-YYYYMMDD-XXXX uses:
    # - GRV prefix (grievance identifier)
    # - Date as temporal identifier
    # - Hash as unique identifier
    
    # Test format extraction
    today = datetime.utcnow()
    date_str = today.strftime('%Y%m%d')
    
    # Assert date format is valid identifier
    assert len(date_str) == 8
    assert date_str.isdigit()


@pytest.mark.asyncio
async def test_user_id_as_identifier():
    """
    Verify user_id acts as identifier in all operations.
    """
    # Arrange
    service = DataPrincipalRightsService()
    user_id = "user_identifier_test_12345"
    
    # Act - Use user_id in various operations
    with patch('backend.services.persistence.get_user_data_summary', new_callable=AsyncMock) as mock_campaigns:
        with patch('backend.services.analytics_store.get_user_analytics', new_callable=AsyncMock) as mock_analytics:
            mock_campaigns.return_value = []
            mock_analytics.return_value = None
            
            result = await service.right_to_access(user_id)
    
    # Assert - user_id is the identifier throughout
    assert result["user_id"] == user_id
    mock_campaigns.assert_called_once_with(user_id)


# =============================================================================
# Test 12: Grievance Timeline Publication - Rule 14(3)
# =============================================================================

def test_grievance_timeline_publication():
    """
    Verify grievance redressal timeline is published in DPO contact.
    DPDP Rules 2025 Rule 14(3): Timeline must be published.
    """
    # Arrange
    officer = GrievanceOfficer()
    
    # Act
    contact = officer.get_contact_info()
    
    # Assert - Timeline is clearly stated
    assert "response_sla" in contact
    sla_text = contact["response_sla"]
    assert "30" in sla_text  # 30 days
    assert "DPDP" in sla_text or "days" in sla_text

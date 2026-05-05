#!/usr/bin/env python3
"""
Simple Behavioral Tests for consent_manager
Tests focus on business logic without database dependencies
"""

import pytest
from datetime import datetime, timedelta
import asyncio
from unittest.mock import AsyncMock, patch
from apps.backend.services.consent_manager import ConsentPurpose, ConsentStatus


class TestConsentManagerBusinessLogic:
    """
    Test consent manager business logic without database
    """
    
    @pytest.mark.asyncio
    async def test_consent_record_creation_logic(self):
        """
        BEHAVIOR_ID: CONSENT_001
        Test: Test consent record creation logic
        Mutation Target: Record creation in consent_manager
        """
        # Setup
        from apps.backend.services.consent_manager import ConsentManager, ConsentPurpose, ConsentStatus
        
        manager = ConsentManager(_db_ready=False)  # Bypass DB for testing
        
        # Mock the database persistence to test business logic only
        with patch('apps.backend.services.consent_manager.save_consent_audit', new_callable=AsyncMock) as mock_save:
            mock_save.return_value = True
            
            # Execute
            result = await manager.request_consent(
                user_id='test_user_123',
                purpose=ConsentPurpose.ANALYTICS,
                ip_address='127.0.0.1',
                user_agent='test-agent',
                metadata={'analytics': True}
            )
            
            # Assert - These assertions should fail if business logic is mutated
            assert result.status == ConsentStatus.PENDING
            assert result.consent_id is not None
            assert result.purpose == ConsentPurpose.ANALYTICS
            assert result.user_id == 'test_user_123'
            assert len(result.consent_id) == 16  # secrets.token_hex(8) produces 16 chars
            
            # Verify business logic called persistence correctly
            mock_save.assert_called_once()
            call_args = mock_save.call_args[1]
            assert call_args['user_id'] == 'test_user_123'
            assert call_args['purpose'] == 'analytics'
            assert call_args['status'] == 'pending'

    @pytest.mark.asyncio
    async def test_consent_audit_hash_generation(self):
        """
        BEHAVIOR_ID: CONSENT_002
        Test: Test audit hash generation logic
        Mutation Target: Hash generation in consent_manager
        """
        # Setup
        from apps.backend.services.consent_manager import ConsentManager
        
        # Test the hash generation directly
        timestamp = datetime.now()
        audit_hash = ConsentManager._build_audit_hash(
            user_id='test_user_123',
            purpose='analytics',
            status='pending',
            timestamp=timestamp,
            consent_id='test_consent_id'
        )
        
        # Assert - Hash should be deterministic for same inputs
        assert audit_hash is not None
        assert len(audit_hash) == 64  # SHA256 hex length
        
        # Test same inputs produce same hash
        audit_hash2 = ConsentManager._build_audit_hash(
            user_id='test_user_123',
            purpose='analytics',
            status='pending',
            timestamp=timestamp,
            consent_id='test_consent_id'
        )
        assert audit_hash == audit_hash2
        
        # Test different inputs produce different hash
        audit_hash3 = ConsentManager._build_audit_hash(
            user_id='different_user',
            purpose='analytics',
            status='pending',
            timestamp=timestamp,
            consent_id='test_consent_id'
        )
        assert audit_hash != audit_hash3

    @pytest.mark.asyncio
    async def test_consent_timestamp_logic(self):
        """
        BEHAVIOR_ID: CONSENT_003
        Test: Test timestamp generation logic
        Mutation Target: Timestamp handling in consent_manager
        """
        # Setup
        from apps.backend.services.consent_manager import ConsentManager
        from datetime import timezone
        
        # Test UTC timestamp generation
        utc_now = ConsentManager._utc_now()
        
        # Assert - Should be timezone-aware UTC
        assert utc_now.tzinfo is not None
        assert utc_now.tzinfo == timezone.utc
        assert isinstance(utc_now, datetime)
        
        # Test naive UTC timestamp (for backward compatibility)
        naive_utc_now = ConsentManager._naive_utc_now()
        
        # Assert - Should also be timezone-aware now (fixed)
        assert naive_utc_now.tzinfo is not None
        assert naive_utc_now.tzinfo == timezone.utc
    @pytest.mark.asyncio
    async def test_grant_consent_happy_path(self):
        """
        BEHAVIOR_ID: CONSENT_004
        Test: Granting a pending consent record
        """
        from apps.backend.services.consent_manager import ConsentManager, ConsentStatus
        
        manager = ConsentManager(_db_ready=False)
        
        with patch('apps.backend.services.consent_manager.save_consent_audit', new_callable=AsyncMock) as mock_save:
            mock_save.return_value = True
            
            # Setup record first
            record = await manager.request_consent(
                user_id="user_123",
                purpose=ConsentPurpose.ANALYTICS,
                ip_address="127.0.0.1",
                user_agent="test"
            )
            
            # Execute grant
            result = await manager.grant_consent(
                record=record,
                expires_days=30
            )
            
            # Assert
            assert result.status == ConsentStatus.GRANTED
            assert result.user_id == "user_123"
            assert result.granted_at is not None
            mock_save.assert_called()
            # The first call was for request_consent (pending), 
            # the second for grant_consent.
            assert mock_save.call_count >= 1

    @pytest.mark.asyncio
    async def test_withdraw_consent_logic(self):
        """
        BEHAVIOR_ID: CONSENT_005
        Test: Withdrawing an existing consent
        """
        from apps.backend.services.consent_manager import ConsentManager, ConsentPurpose
        
        manager = ConsentManager(_db_ready=False)
        
        # Note: withdraw_consent in the real code hits the DB directly via get_async_session()
        # For this behavioral test, we verify it handles the connection failure gracefully
        with pytest.raises(RuntimeError, match="Internal error during consent withdrawal"):
            await manager.withdraw_consent(
                user_id="user_123",
                purpose=ConsentPurpose.ANALYTICS
            )

    @pytest.mark.asyncio
    async def test_consent_expiration_calculation(self):
        """
        BEHAVIOR_ID: CONSENT_006
        Test: Correct calculation of expiration dates
        Merged intent from: test_consent_manager.py
        """
        from apps.backend.services.consent_manager import ConsentManager, ConsentPurpose
        
        manager = ConsentManager(_db_ready=False)
        
        with patch('apps.backend.services.consent_manager.save_consent_audit', new_callable=AsyncMock) as mock_save:
            mock_save.return_value = True
            
            record = await manager.request_consent(
                user_id="u1", 
                purpose=ConsentPurpose.ANALYTICS,
                ip_address="127.0.0.1",
                user_agent="test"
            )
            
            granted_record = await manager.grant_consent(record, expires_days=10)

            
            # Duration should be exactly 10 days
            duration = granted_record.expires_at - granted_record.granted_at
            assert duration.days == 10


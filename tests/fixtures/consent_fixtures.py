"""
Industrial-grade ConsentAudit fixtures for deep testing.

2026 Standard: Provides deterministic, cryptographically-auditable consent records
for DPDP Act 2023 compliance testing.
"""

import uuid
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Optional, List, Dict, Any
from dataclasses import dataclass

import pytest
import pytest_asyncio


@dataclass
class ConsentAuditFactory:
    """
    Factory for creating ConsentAudit records with proper audit hashing.
    
    Ensures all records meet DPDP Section 6 cryptographic evidence requirements.
    """
    
    @staticmethod
    def _generate_audit_hash(
        user_id: str,
        purpose: str,
        status: str,
        timestamp: datetime,
        consent_id: Optional[str] = None
    ) -> str:
        """Generate cryptographically stable audit hash per DPDP requirements."""
        data = f"{user_id}:{purpose}:{status}:{timestamp.isoformat()}:{consent_id or ''}"
        return hashlib.sha256(data.encode()).hexdigest()
    
    @classmethod
    def create_granted(
        cls,
        user_id: str,
        purpose: str = "marketing",
        granted_at: Optional[datetime] = None,
        expires_days: int = 365,
        ip_address: str = "192.168.1.1",
        consent_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create a GRANTED ConsentAudit record.
        
        Args:
            user_id: Unique user identifier
            purpose: Consent purpose (marketing, analytics, etc.)
            granted_at: When consent was granted (defaults to now)
            expires_days: Days until expiration (default 365 per DPDP)
            ip_address: IP address for audit trail
            consent_id: Optional explicit consent ID
        
        Returns:
            Dict suitable for ConsentAudit(**data) instantiation
        """
        now = granted_at or datetime.now(timezone.utc)
        expires = now + timedelta(days=expires_days) if expires_days else None
        cid = consent_id or f"consent_{uuid.uuid4().hex[:16]}"
        
        audit_hash = cls._generate_audit_hash(
            user_id=user_id,
            purpose=purpose,
            status="granted",
            timestamp=now,
            consent_id=cid
        )
        
        return {
            "id": uuid.uuid4(),
            "user_id": user_id,
            "purpose": purpose,
            "status": "granted",
            "granted_at": now,
            "expires_at": expires,
            "ip_address": ip_address,
            "audit_hash": audit_hash,
        }
    
    @classmethod
    def create_withdrawn(
        cls,
        user_id: str,
        purpose: str = "marketing",
        granted_at: Optional[datetime] = None,
        withdrawn_at: Optional[datetime] = None,
        ip_address: str = "192.168.1.1",
        consent_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Create a withdrawn consent record (was granted, now withdrawn)."""
        now = datetime.now(timezone.utc)
        granted = granted_at or (now - timedelta(days=30))
        withdrawn = withdrawn_at or now
        cid = consent_id or f"consent_{uuid.uuid4().hex[:16]}"
        
        audit_hash = cls._generate_audit_hash(
            user_id=user_id,
            purpose=purpose,
            status="withdrawn",
            timestamp=withdrawn,
            consent_id=cid
        )
        
        return {
            "id": uuid.uuid4(),
            "user_id": user_id,
            "purpose": purpose,
            "status": "withdrawn",  # withdrawn status
            "granted_at": granted,
            "expires_at": withdrawn,  # expired at withdrawal time
            "ip_address": ip_address,
            "audit_hash": audit_hash,
        }
    
    @classmethod
    def create_expired(
        cls,
        user_id: str,
        purpose: str = "marketing",
        granted_at: Optional[datetime] = None,
        expired_at: Optional[datetime] = None,
        ip_address: str = "192.168.1.1",
        consent_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Create an expired consent record (beyond 365 days)."""
        now = datetime.now(timezone.utc)
        granted = granted_at or (now - timedelta(days=400))  # Way past expiration
        expired = expired_at or (granted + timedelta(days=365))
        cid = consent_id or f"consent_{uuid.uuid4().hex[:16]}"
        
        audit_hash = cls._generate_audit_hash(
            user_id=user_id,
            purpose=purpose,
            status="expired",
            timestamp=expired,
            consent_id=cid
        )
        
        return {
            "id": uuid.uuid4(),
            "user_id": user_id,
            "purpose": purpose,
            "status": "granted",  # Still marked granted, but expired
            "granted_at": granted,
            "expires_at": expired,
            "ip_address": ip_address,
            "audit_hash": audit_hash,
        }
    
    @classmethod
    def create_pending(
        cls,
        user_id: str,
        purpose: str = "marketing",
        ip_address: str = "192.168.1.1",
        consent_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Create a pending consent request (not yet granted)."""
        cid = consent_id or f"consent_{uuid.uuid4().hex[:16]}"
        now = datetime.now(timezone.utc)
        
        # Pending records have no granted_at, no expires_at
        audit_hash = cls._generate_audit_hash(
            user_id=user_id,
            purpose=purpose,
            status="pending",
            timestamp=now,
            consent_id=cid
        )
        
        return {
            "id": uuid.uuid4(),
            "user_id": user_id,
            "purpose": purpose,
            "status": "pending",
            "granted_at": None,
            "expires_at": None,
            "ip_address": ip_address,
            "audit_hash": audit_hash,
        }


@pytest_asyncio.fixture
async def consent_audit_seeder(db_session):
    """
    Industrial-grade fixture for seeding ConsentAudit records.
    
    Provides factory methods to create properly hashed, DPDP-compliant
    consent records in the test database.
    
    Usage:
        async def test_consent_lifecycle(consent_audit_seeder):
            # Seed a granted consent
            audit = await consent_audit_seeder.seed_granted(
                user_id="user_123",
                purpose="marketing"
            )
            
            # Now query will find this record
            manager = ConsentManager()
            is_valid = await manager.verify_consent("user_123", ConsentPurpose.MARKETING)
            assert is_valid is True
    """
    from backend.services.db import get_async_session
    from backend.services.db_models import ConsentAudit
    
    created_records: List[ConsentAudit] = []
    
    async def seed_granted(
        user_id: str,
        purpose: str = "marketing",
        granted_at: Optional[datetime] = None,
        expires_days: int = 365,
        ip_address: str = "192.168.1.1",
        consent_id: Optional[str] = None
    ) -> ConsentAudit:
        """Seed a granted consent record."""
        data = ConsentAuditFactory.create_granted(
            user_id=user_id,
            purpose=purpose,
            granted_at=granted_at,
            expires_days=expires_days,
            ip_address=ip_address,
            consent_id=consent_id
        )
        
        async with get_async_session() as session:
            audit = ConsentAudit(**data)
            session.add(audit)
            await session.commit()
            # Refresh to get DB-generated fields
            await session.refresh(audit)
            created_records.append(audit)
            return audit
    
    async def seed_withdrawn(
        user_id: str,
        purpose: str = "marketing",
        granted_at: Optional[datetime] = None,
        withdrawn_at: Optional[datetime] = None,
        ip_address: str = "192.168.1.1",
        consent_id: Optional[str] = None
    ) -> ConsentAudit:
        """Seed a withdrawn consent record."""
        data = ConsentAuditFactory.create_withdrawn(
            user_id=user_id,
            purpose=purpose,
            granted_at=granted_at,
            withdrawn_at=withdrawn_at,
            ip_address=ip_address,
            consent_id=consent_id
        )
        
        async with get_async_session() as session:
            audit = ConsentAudit(**data)
            session.add(audit)
            await session.commit()
            await session.refresh(audit)
            created_records.append(audit)
            return audit
    
    async def seed_expired(
        user_id: str,
        purpose: str = "marketing",
        granted_at: Optional[datetime] = None,
        ip_address: str = "192.168.1.1",
        consent_id: Optional[str] = None
    ) -> ConsentAudit:
        """Seed an expired consent record (granted > 365 days ago)."""
        data = ConsentAuditFactory.create_expired(
            user_id=user_id,
            purpose=purpose,
            granted_at=granted_at,
            ip_address=ip_address,
            consent_id=consent_id
        )
        
        async with get_async_session() as session:
            audit = ConsentAudit(**data)
            session.add(audit)
            await session.commit()
            await session.refresh(audit)
            created_records.append(audit)
            return audit
    
    async def seed_multiple(
        records_data: List[Dict[str, Any]]
    ) -> List[ConsentAudit]:
        """Seed multiple consent records in a single transaction."""
        async with get_async_session() as session:
            audits = []
            for data in records_data:
                audit = ConsentAudit(**data)
                session.add(audit)
                audits.append(audit)
            await session.commit()
            # Refresh all
            for audit in audits:
                await session.refresh(audit)
            created_records.extend(audits)
            return audits
    
    # Yield the seeder interface
    yield type('Seeder', (), {
        'seed_granted': seed_granted,
        'seed_withdrawn': seed_withdrawn,
        'seed_expired': seed_expired,
        'seed_multiple': seed_multiple,
        'factory': ConsentAuditFactory,
    })()
    
    # Cleanup: Remove all created records
    async with get_async_session() as session:
        for audit in created_records:
            try:
                await session.delete(audit)
            except Exception:
                pass  # May already be deleted
        await session.commit()


@pytest_asyncio.fixture
async def consent_test_scenario(db_session, consent_audit_seeder):
    """
    Pre-built test scenarios for common consent patterns.
    
    Provides ready-made consent states:
    - Single granted consent
    - Multiple purposes for one user  
    - Withdrawn consent
    - Expired consent
    - Mixed scenario (granted + withdrawn)
    
    Usage:
        async def test_summary(consent_test_scenario):
            scenario = await consent_test_scenario.mixed_user("user_123")
            # scenario contains granted and withdrawn consents
            summary = await manager.get_consent_summary("user_123")
            assert summary["consents"] == 2
    """
    
    async def single_granted(user_id: str, purpose: str = "marketing"):
        """Single granted consent for a user."""
        audit = await consent_audit_seeder.seed_granted(
            user_id=user_id,
            purpose=purpose
        )
        return {"granted": [audit], "user_id": user_id}
    
    async def multiple_purposes(user_id: str, purposes: List[str] = None):
        """Multiple granted consents for different purposes."""
        purposes = purposes or ["marketing", "analytics"]
        audits = []
        for purpose in purposes:
            audit = await consent_audit_seeder.seed_granted(
                user_id=user_id,
                purpose=purpose
            )
            audits.append(audit)
        return {"granted": audits, "user_id": user_id, "purposes": purposes}
    
    async def withdrawn(user_id: str, purpose: str = "marketing"):
        """A consent that was granted then withdrawn."""
        # First create granted, then simulate withdrawal by seeding withdrawn record
        # In real flow this would be an update, but for testing we seed directly
        withdrawn_audit = await consent_audit_seeder.seed_withdrawn(
            user_id=user_id,
            purpose=purpose
        )
        return {"withdrawn": [withdrawn_audit], "user_id": user_id}
    
    async def expired(user_id: str, purpose: str = "marketing"):
        """An expired consent (granted > 365 days ago)."""
        audit = await consent_audit_seeder.seed_expired(
            user_id=user_id,
            purpose=purpose
        )
        return {"expired": [audit], "user_id": user_id}
    
    async def mixed_user(user_id: str):
        """Mix of granted and withdrawn consents for comprehensive testing."""
        marketing_granted = await consent_audit_seeder.seed_granted(
            user_id=user_id,
            purpose="marketing"
        )
        analytics_withdrawn = await consent_audit_seeder.seed_withdrawn(
            user_id=user_id,
            purpose="analytics"
        )
        auth_granted = await consent_audit_seeder.seed_granted(
            user_id=user_id,
            purpose="authentication"
        )
        return {
            "granted": [marketing_granted, auth_granted],
            "withdrawn": [analytics_withdrawn],
            "user_id": user_id,
            "total": 3
        }
    
    yield type('Scenarios', (), {
        'single_granted': single_granted,
        'multiple_purposes': multiple_purposes,
        'withdrawn': withdrawn,
        'expired': expired,
        'mixed_user': mixed_user,
    })()

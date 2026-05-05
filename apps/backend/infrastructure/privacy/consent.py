"""Consent management system for DPDP Act 2023 compliance.

2026 REFACTOR: Now supports Dependency Injection for testability.
"""

import hashlib
import hmac
import logging
import secrets
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import Enum
from typing import Any

from backend.core.db.models import ConsentAudit
from backend.core.db.session import get_db_session
from backend.core.persistence.service import save_consent_audit
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import or_, select

logger = logging.getLogger(__name__)


@dataclass
class ConsentManagerConfig:
    """Configuration for consent manager - enables DI for testing."""

    default_consent_version: str = "1.0"
    consent_expiry_days: int = 365
    audit_log_enabled: bool = True
    max_retries: int = 3
    retry_delay: float = 0.1

    # Injected dependencies for testing
    session_provider: Callable[[], Any] | None = None
    save_audit_fn: Callable[[Any], Awaitable[None]] | None = None
    now_fn: Callable[[], datetime] | None = None
    secrets_token_fn: Callable[[int], str] | None = None

    # Test mode
    test_mode: bool = False


class ConsentPurpose(str, Enum):
    AUTHENTICATION = "authentication"
    CAMPAIGN_GENERATION = "campaign_generation"
    ANALYTICS = "analytics"
    MARKETING = "marketing"
    PROFILING = "profiling"  # DPDPA 2023: Personalized recommendations
    THIRD_PARTY_SHARING = "third_party_sharing"


class ConsentStatus(str, Enum):
    GRANTED = "granted"
    WITHDRAWN = "withdrawn"
    EXPIRED = "expired"
    PENDING = "pending"


class ConsentRecord(BaseModel):
    """Record of user consent."""

    model_config = ConfigDict(validate_assignment=True)

    consent_id: str
    user_id: str
    purpose: ConsentPurpose
    status: ConsentStatus
    granted_at: datetime | None = None
    withdrawn_at: datetime | None = None
    expires_at: datetime | None = None
    version: str
    ip_address: str | None = None
    user_agent: str | None = None
    metadata: dict[str, str] = Field(default_factory=dict)

    @field_validator("consent_id")
    @classmethod
    def validate_consent_id(cls, value: str) -> str:
        if not value or not isinstance(value, str):
            raise ValueError("consent_id must be a non-empty string")
        if len(value) < 3 or len(value) > 64:
            raise ValueError("consent_id must be between 3 and 64 characters")
        return value

    def to_audit_log(self) -> dict:
        return {
            "consent_id": self.consent_id,
            "user_id": self.user_id,
            "purpose": self.purpose.value,
            "status": self.status.value,
            "granted_at": self.granted_at.isoformat() if self.granted_at else None,
            "version": self.version,
            "audit_hash": hashlib.sha256(
                f"{self.user_id}:{self.purpose.value}:{self.status.value}".encode()
            ).hexdigest(),
        }


class ConsentManager:
    """Manage user consent per DPDP Act 2023 requirements."""

    def __init__(self, config: ConsentManagerConfig | None = None):
        self.config = config or ConsentManagerConfig()
        self._consent_cache: dict[str, ConsentRecord] = {}
        from backend.core.db import is_postgres_configured

        self._db_check = is_postgres_configured
        self.db_ready = None
        self.required_consents = [
            ConsentPurpose.AUTHENTICATION.value,
            ConsentPurpose.CAMPAIGN_GENERATION.value,
        ]

    def _now(self) -> datetime:
        if self.config.now_fn:
            return self.config.now_fn()
        return datetime.now(UTC)

    def _generate_token(self, nbytes: int = 8) -> str:
        if self.config.secrets_token_fn:
            return self.config.secrets_token_fn(nbytes)
        return secrets.token_hex(nbytes)

    def _get_session(self):
        if self.config.session_provider:
            return self.config.session_provider()
        return get_db_session()

    async def _save_audit(self, record: ConsentRecord) -> None:
        if self.config.save_audit_fn:
            import inspect

            if inspect.iscoroutinefunction(self.config.save_audit_fn):
                await self.config.save_audit_fn(record)
            else:
                self.config.save_audit_fn(record)

    def _is_db_available(self) -> bool:
        if self.db_ready is False:
            return False
        if self.db_ready is None:
            self.db_ready = self._db_check()
        return self.db_ready

    @staticmethod
    def _utc_now() -> datetime:
        return datetime.now(UTC)

    @staticmethod
    def _build_audit_hash(
        *,
        user_id: str,
        purpose: str,
        status: str,
        timestamp: datetime,
        consent_id: str | None = None,
    ) -> str:
        ts = timestamp.astimezone(UTC).isoformat()
        parts = [user_id, purpose, status, ts]
        if consent_id:
            parts.append(consent_id)
        material = ":".join(parts)
        return hashlib.sha256(material.encode()).hexdigest()

    @staticmethod
    def verify_audit_hash(expected_hash: str, actual_hash: str) -> bool:
        """Constant-time compare for audit hash verification flows."""
        return hmac.compare_digest(expected_hash, actual_hash)

    async def request_consent(
        self,
        user_id: str,
        purpose: ConsentPurpose,
        ip_address: str,
        user_agent: str,
        metadata: dict | None = None,
    ) -> ConsentRecord:
        consent_id = self._generate_token(8)
        consent = ConsentRecord(
            consent_id=consent_id,
            user_id=user_id,
            purpose=purpose,
            status=ConsentStatus.PENDING,
            ip_address=ip_address,
            user_agent=user_agent,
            version="1.0",
            metadata=metadata or {},
        )
        requested_at = self._utc_now()
        audit_hash = self._build_audit_hash(
            user_id=user_id,
            purpose=purpose.value,
            status=ConsentStatus.PENDING.value,
            timestamp=requested_at,
            consent_id=consent.consent_id,
        )

        if self.config.audit_log_enabled:
            await self._save_audit(consent)

        success = await save_consent_audit(
            user_id=user_id,
            purpose=purpose.value,
            status=ConsentStatus.PENDING.value,
            ip_address=ip_address,
            audit_hash=audit_hash,
        )
        if not success:
            raise RuntimeError("Failed to persist pending consent audit record")

        return consent

    async def grant_consent(
        self, record: ConsentRecord | str, expires_days: int = 365
    ) -> ConsentRecord:
        if isinstance(record, str):
            raise ValueError(f"Consent record {record} not found or invalid format")

        if not self._is_db_available():
            raise RuntimeError("Database unavailable")

        granted_at = self._utc_now()
        expires_at = granted_at + timedelta(days=expires_days)
        audit_hash = self._build_audit_hash(
            user_id=record.user_id,
            purpose=record.purpose.value,
            status=ConsentStatus.GRANTED.value,
            timestamp=granted_at,
            consent_id=record.consent_id,
        )

        success = await save_consent_audit(
            user_id=record.user_id,
            purpose=record.purpose.value,
            status=ConsentStatus.GRANTED.value,
            granted_at=granted_at,
            expires_at=expires_at,
            ip_address=record.ip_address,
            audit_hash=audit_hash,
        )

        if not success:
            raise RuntimeError("Failed to persist consent audit record")

        record.status = ConsentStatus.GRANTED
        record.granted_at = granted_at
        record.expires_at = expires_at
        return record

    async def withdraw_consent(
        self, consent_id: str, user_id: str, reason: str | None = None
    ) -> bool:
        try:
            async with self._get_session() as session:
                result = await session.execute(
                    select(ConsentAudit).where(
                        ConsentAudit.id == consent_id, ConsentAudit.user_id == user_id
                    )
                )
                audit_record = result.scalar_one_or_none()
                if audit_record:
                    audit_record.status = ConsentStatus.WITHDRAWN.value
                    audit_record.withdrawn_at = self._now()
                    await session.commit()
                    return True
                return False
        except Exception as e:
            logger.error(f"Error withdrawing consent: {e}")
            return False

    async def verify_consent(self, user_id: str, purpose: ConsentPurpose) -> bool:
        if not self._is_db_available():
            return False
        async with get_db_session() as session:
            try:
                now = self._utc_now()
                stmt = (
                    select(ConsentAudit)
                    .where(
                        ConsentAudit.user_id == user_id,
                        ConsentAudit.purpose == purpose.value,
                        ConsentAudit.status == ConsentStatus.GRANTED.value,
                        or_(
                            ConsentAudit.expires_at.is_(None),
                            ConsentAudit.expires_at > now,
                        ),
                    )
                    .order_by(ConsentAudit.granted_at.desc())
                    .limit(1)
                )
                result = await session.execute(stmt)
                record = result.scalar()
                return record is not None
            except Exception as e:
                logger.error(f"Failed to verify consent: {e}")
                return False

    async def get_consent_summary(self, user_id: str) -> dict:
        if not self._is_db_available():
            return {"user_id": user_id, "required_granted": False, "consents": []}
        async with get_db_session() as session:
            try:
                stmt = (
                    select(ConsentAudit)
                    .where(ConsentAudit.user_id == user_id)
                    .order_by(ConsentAudit.granted_at.asc())
                )
                result = await session.execute(stmt)
                all_records = result.scalars().all()
                latest_records = {r.purpose: r for r in all_records}
                records = list(latest_records.values())
                granted_purposes = {
                    r.purpose for r in records if r.status == ConsentStatus.GRANTED.value
                }
                required_granted = (
                    all(p in granted_purposes for p in self.required_consents) if records else True
                )
                return {
                    "user_id": user_id,
                    "required_granted": required_granted,
                    "consents": [
                        {
                            "purpose": r.purpose,
                            "status": r.status,
                            "granted_at": r.granted_at.isoformat() if r.granted_at else None,
                            "expires_at": r.expires_at.isoformat() if r.expires_at else None,
                        }
                        for r in records
                    ],
                }
            except Exception as e:
                logger.error(f"Failed to get consent summary: {e}")
                return {"user_id": user_id, "required_granted": False, "consents": []}


consent_manager = ConsentManager()


def get_consent_manager() -> ConsentManager:
    return consent_manager

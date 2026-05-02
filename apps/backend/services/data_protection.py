"""Cryptography and data protection utilities."""

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64
import os
from typing import Optional
import logging
import hmac

logger = logging.getLogger(__name__)


class DataEncryption:
    """Encrypt sensitive data at rest."""

    def __init__(self, key: Optional[bytes] = None):
        if key is None:
            # Generate key from environment variable
            key = os.getenv("ENCRYPTION_KEY")
            if key:
                key = key.encode()
            else:
                app_env = (os.getenv("APP_ENV") or "development").lower()
                if any(
                    prod in app_env
                    for prod in ("prod", "production", "stage", "staging", "live")
                ):
                    raise RuntimeError(
                        "ENCRYPTION_KEY must be set in production-like environments."
                    )
                # Generate new key (development-only fallback)
                key = Fernet.generate_key()
                logger.warning(
                    "Using auto-generated encryption key in development mode"
                )

        self.fernet = Fernet(key)

    def encrypt(self, data: str) -> str:
        """Encrypt string data."""
        return self.fernet.encrypt(data.encode()).decode()

    def decrypt(self, encrypted: str) -> str:
        """Decrypt string data."""
        return self.fernet.decrypt(encrypted.encode()).decode()

    def encrypt_dict(self, data: dict) -> dict:
        """Encrypt all string values in dictionary."""
        encrypted = {}
        for key, value in data.items():
            if isinstance(value, str) and self._is_sensitive(key):
                encrypted[key] = self.encrypt(value)
            else:
                encrypted[key] = value
        return encrypted

    def _is_sensitive(self, key: str) -> bool:
        """Check if field name indicates sensitive data."""
        sensitive_patterns = [
            "password",
            "secret",
            "token",
            "key",
            "api_key",
            "credit_card",
            "ssn",
            "phone",
            "email",
            "address",
        ]
        return any(pattern in key.lower() for pattern in sensitive_patterns)


class PIIProtector:
    """Protect Personally Identifiable Information."""

    @staticmethod
    def mask_email(email: str) -> str:
        """Mask email address."""
        if "@" not in email:
            return email

        local, domain = email.split("@")
        masked_local = (
            local[0] + "*" * (len(local) - 2) + local[-1]
            if len(local) > 2
            else "*" * len(local)
        )
        return f"{masked_local}@{domain}"

    @staticmethod
    def mask_phone(phone: str) -> str:
        """Mask phone number."""
        digits = "".join(c for c in phone if c.isdigit())
        if len(digits) >= 10:
            return f"{digits[:2]}****{digits[-4:]}"
        return "*" * len(phone)

    @staticmethod
    def mask_credit_card(card: str) -> str:
        """Mask credit card number."""
        digits = "".join(c for c in card if c.isdigit())
        if len(digits) >= 4:
            return "*" * (len(digits) - 4) + digits[-4:]
        return "*" * len(card)

    @classmethod
    def sanitize_for_logs(cls, data: dict) -> dict:
        """Sanitize data for logging."""
        sanitized = {}
        for key, value in data.items():
            if isinstance(value, str):
                if "email" in key.lower():
                    sanitized[key] = cls.mask_email(value)
                elif "phone" in key.lower() or "mobile" in key.lower():
                    sanitized[key] = cls.mask_phone(value)
                elif "credit_card" in key.lower() or "card_number" in key.lower():
                    sanitized[key] = cls.mask_credit_card(value)
                elif any(
                    pattern in key.lower()
                    for pattern in ["password", "secret", "token", "key"]
                ):
                    sanitized[key] = "*" * len(value)
                else:
                    sanitized[key] = value
            else:
                sanitized[key] = value
        return sanitized


class SecureHasher:
    """Secure hashing utilities."""

    @staticmethod
    def hash_sensitive_data(data: str, salt: Optional[bytes] = None) -> str:
        """Hash sensitive data with salt."""
        if salt is None:
            salt = os.urandom(16)

        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )

        key = base64.urlsafe_b64encode(kdf.derive(data.encode()))
        return f"{base64.urlsafe_b64encode(salt).decode()}:{key.decode()}"

    @staticmethod
    def verify_hash(data: str, hashed: str) -> bool:
        """Verify data against hash."""
        try:
            salt_b64, key = hashed.split(":")
            salt = base64.urlsafe_b64decode(salt_b64)

            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=100000,
            )

            expected_key = base64.urlsafe_b64encode(kdf.derive(data.encode())).decode()
            return hmac.compare_digest(key, expected_key)
        except Exception:
            return False


# Global instances
data_encryption = DataEncryption()
pii_protector = PIIProtector()
secure_hasher = SecureHasher()

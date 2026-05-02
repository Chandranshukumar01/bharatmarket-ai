"""Input validation and sanitization for security."""

import re
from typing import Any
from pydantic import BaseModel, validator
from datetime import datetime
import bleach
import logging
from pathlib import Path
import os

logger = logging.getLogger(__name__)


class ValidationError(Exception):
    """Input validation failed."""

    pass


class SanitizedInput(BaseModel):
    """Base model for sanitized inputs."""

    @validator("*", pre=True)
    def sanitize_string(cls, v):
        """Sanitize string inputs."""
        if isinstance(v, str):
            # Remove null bytes
            v = v.replace("\x00", "")
            # Strip whitespace
            v = v.strip()
        return v


class CampaignGenerationInput(SanitizedInput):
    """Validated campaign generation input."""

    city: str
    festival: str
    business_type: str
    budget: float
    language: str = "hindi"
    tone: str = "balanced"
    optimize_revenue: bool = False

    @validator("city")
    def validate_city(cls, v):
        if not v or not v.strip():
            raise ValueError("City cannot be empty")
        # Allow only alphanumeric, spaces, and hyphens
        if not re.match(r"^[a-zA-Z0-9\s\-]+$", v):
            raise ValueError("City contains invalid characters")
        return v.lower().strip()

    @validator("festival")
    def validate_festival(cls, v):
        if not v or not v.strip():
            raise ValueError("Festival cannot be empty")
        if not re.match(r"^[a-zA-Z0-9_]+$", v):
            raise ValueError("Festival contains invalid characters")
        return v.lower().strip()

    @validator("business_type")
    def validate_business_type(cls, v):
        allowed = [
            "retail",
            "food",
            "services",
            "electronics",
            "textiles",
            "jewelry",
            "healthcare",
        ]
        v = v.lower().strip()
        if v not in allowed:
            raise ValueError(f"Business type must be one of: {', '.join(allowed)}")
        return v

    @validator("budget")
    def validate_budget(cls, v):
        if v <= 0:
            raise ValueError("Budget must be positive")
        if v > 100_000_000:  # 10 crore limit
            raise ValueError("Budget exceeds maximum limit")
        return v

    @validator("language")
    def validate_language(cls, v):
        allowed = [
            "hindi",
            "english",
            "marathi",
            "gujarati",
            "punjabi",
            "bengali",
            "tamil",
            "telugu",
        ]
        v = v.lower().strip()
        if v not in allowed:
            raise ValueError(f"Language must be one of: {', '.join(allowed)}")
        return v


class InputSanitizer:
    """Sanitize user inputs to prevent injection attacks."""

    MAX_INPUT_LENGTH = 10_000

    # SQL injection patterns
    SQL_PATTERNS = [
        r"(\b(SELECT|INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|EXEC|EXECUTE)\b)",
        r"(--|#|\/\*|\*\/)",
        r"(\bUNION\b.*\bSELECT\b)",
        r"(\bOR\b\s+\d+\s*=\s*\d+)",
    ]

    # XSS patterns
    XSS_PATTERNS = [
        r"<script[^>]*>[\s\S]*?</script>",
        r"javascript:",
        r"on\w+\s*=",
        r"<iframe[^>]*>",
    ]
    PATH_TRAVERSAL_PATTERNS = [
        r"\.\.",
        r"[\\/]\.\.[\\/]",
        r"^~",
        r"^[a-zA-Z]:[\\/]",  # absolute Windows drive path
    ]

    @classmethod
    def sanitize_html(cls, text: str) -> str:
        """Sanitize HTML content."""
        allowed_tags = [
            "p",
            "br",
            "strong",
            "em",
            "u",
            "h1",
            "h2",
            "h3",
            "h4",
            "h5",
            "h6",
        ]
        allowed_attrs = {}
        return bleach.clean(
            text, tags=allowed_tags, attributes=allowed_attrs, strip=True
        )

    @classmethod
    def check_sql_injection(cls, text: str) -> bool:
        """Check for potential SQL injection."""
        text_upper = text.upper()
        for pattern in cls.SQL_PATTERNS:
            if re.search(pattern, text_upper, re.IGNORECASE):
                return True
        return False

    @classmethod
    def check_xss(cls, text: str) -> bool:
        """Check for potential XSS."""
        for pattern in cls.XSS_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        return False

    @classmethod
    def validate_input(cls, text: str, field_name: str = "input") -> str:
        """Validate and sanitize input."""
        if len(text) > cls.MAX_INPUT_LENGTH:
            logger.warning("Input length exceeded for %s", field_name)
            raise ValidationError(f"{field_name} exceeds maximum length")
        if cls.check_sql_injection(text):
            logger.warning(f"Potential SQL injection detected in {field_name}")
            raise ValidationError(f"Invalid characters in {field_name}")

        if cls.check_xss(text):
            logger.warning(f"Potential XSS detected in {field_name}")
            raise ValidationError(f"Invalid content in {field_name}")

        # Remove control characters except newlines and tabs
        text = "".join(char for char in text if ord(char) >= 32 or char in "\n\t")

        return text.strip()

    @classmethod
    def sanitize_filename(cls, filename: str) -> str:
        """Allow only safe filename characters and strip risky segments."""
        cleaned = filename.replace("\x00", "").strip()
        cleaned = os.path.basename(cleaned)
        cleaned = re.sub(r"[^a-zA-Z0-9._-]", "_", cleaned)
        cleaned = cleaned.lstrip(".")
        if not cleaned:
            raise ValidationError("Invalid filename")
        return cleaned

    @classmethod
    def validate_file_path(cls, user_path: str, base_dir: str | Path) -> Path:
        """Validate that a user path stays within the allowed base directory."""
        if not isinstance(user_path, str) or not user_path.strip():
            raise ValidationError("File path is required")
        normalized = user_path.replace("\x00", "").strip()
        for pattern in cls.PATH_TRAVERSAL_PATTERNS:
            if re.search(pattern, normalized):
                raise ValidationError("Path traversal detected")
        root = Path(base_dir).resolve()
        candidate = (root / normalized).resolve()
        try:
            candidate.relative_to(root)
        except ValueError as exc:
            raise ValidationError("Path escapes allowed directory") from exc
        return candidate

    @classmethod
    def sanitize_payload(cls, payload: Any, field_name: str = "payload") -> Any:
        """Recursively sanitize common JSON-like payload values."""
        if isinstance(payload, str):
            return cls.validate_input(payload, field_name=field_name)
        if isinstance(payload, list):
            return [cls.sanitize_payload(v, field_name=field_name) for v in payload]
        if isinstance(payload, dict):
            sanitized: dict[str, Any] = {}
            for k, v in payload.items():
                key = cls.validate_input(str(k), field_name=f"{field_name}.key")
                sanitized[key] = cls.sanitize_payload(
                    v, field_name=f"{field_name}.{key}"
                )
            return sanitized
        return payload


class RateLimitValidator:
    """Rate limiting for API endpoints."""

    def __init__(self):
        self.requests: dict = {}

    def is_allowed(
        self, key: str, max_requests: int = 100, window_seconds: int = 3600
    ) -> bool:
        """Check if request is within rate limit."""
        now = datetime.utcnow().timestamp()

        if key not in self.requests:
            self.requests[key] = []

        # Remove old requests outside window
        self.requests[key] = [
            ts for ts in self.requests[key] if now - ts < window_seconds
        ]

        # Check limit
        if len(self.requests[key]) >= max_requests:
            return False

        # Record request
        self.requests[key].append(now)
        return True


# Global validator
rate_limiter = RateLimitValidator()

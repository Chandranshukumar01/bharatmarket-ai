"""Security audit logging for compliance and threat detection.

Logs all API requests with user context for:
- Security incident investigation
- Compliance auditing (SOC2, ISO27001)
- Anomaly detection
- Forensic analysis
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("security.audit")


class AuditLogMiddleware(BaseHTTPMiddleware):
    """
    Comprehensive audit logging for all API requests.

    Captures:
    - Request details (method, path, IP, user agent)
    - Authentication context (user ID, API key hash)
    - Request/response metadata (timing, size, status)
    - Security context (suspicious patterns, rate limit hits)

    Does NOT log:
    - Request/response bodies (PII protection)
    - API keys or passwords
    - Session tokens
    """

    def __init__(self, app):
        super().__init__(app)
        # 2026 Industry Best Practice: Context-aware pattern detection
        # Removed overly broad patterns (;, &&, ||, |) that caused false positives
        # Now uses severity-scored, context-aware detection with regex-based checks
        self.suspicious_patterns = [
            # Path traversal (high confidence, severity 8)
            ("../", "path_traversal", 8),
            ("..\\", "path_traversal", 8),
            # XSS attempts (severity 8)
            ("<script", "xss", 8),
            ("javascript:", "xss", 8),
        ]
        # Regex-based high-signal checks to reduce false positives.
        # 2026 Pattern: Context-aware detection requires additional context for SQL/command injection
        self._suspicious_regexes = [
            # Path traversal (high confidence)
            re.compile(r"(\.\./|\.\.\\)"),
            # XSS (tag-based)
            re.compile(r"<\s*script\b", re.IGNORECASE),
            re.compile(r"javascript\s*:", re.IGNORECASE),
            # SQL injection - requires FROM/INTO/TABLE context (medium confidence)
            re.compile(
                r"\b(select|insert|update|delete|drop)\b\s+.+\b(from|into|table)\b",
                re.IGNORECASE,
            ),
            # SQL comment-based attacks with execution context (high confidence)
            re.compile(
                r"(%3B|;)\s*(--|#|/\*|\*/|\bshutdown\b|\bexec\b)", re.IGNORECASE
            ),
            # Command injection - requires shell/command context (high confidence)
            re.compile(
                r"[|;`$()]\s*(sh|bash|powershell|cmd|python|perl)\b", re.IGNORECASE
            ),
            # Suspicious double pipes with command execution (medium confidence)
            re.compile(r"(\|\||&&)\s*[a-zA-Z_-]+\s*", re.IGNORECASE),
        ]

    async def dispatch(self, request: Request, call_next):
        start_time = time.time()

        # Build audit context
        audit_entry = self._build_audit_entry(request)

        # Check for suspicious patterns
        audit_entry["security_flags"] = self._check_suspicious(request)

        try:
            response = await call_next(request)

            # Add response metadata
            audit_entry["response"] = {
                "status_code": response.status_code,
                "duration_ms": round((time.time() - start_time) * 1000, 2),
                "content_length": response.headers.get("content-length"),
            }

            # Flag security events
            if response.status_code == 429:
                audit_entry["security_flags"].append("rate_limit_exceeded")
            if response.status_code == 401:
                audit_entry["security_flags"].append("auth_failure")
            if response.status_code == 403:
                audit_entry["security_flags"].append("access_denied")

            # Log based on severity
            # 2026 Industrial Pattern: Inner-Unwrapper for background telemetry
            # Ensures middleware failures never leak into the main user request
            try:
                self._log_entry(audit_entry)
            except Exception as le:
                logger.error(f"AUDIT_TELEMETRY_FAILURE: {le}")

            # Add security headers to response
            response.headers["X-Request-ID"] = audit_entry["request_id"]

            return response

        except Exception as e:
            audit_entry["response"] = {
                "status_code": 500,
                "duration_ms": round((time.time() - start_time) * 1000, 2),
                "error": str(e),
            }
            audit_entry["security_flags"].append("server_error")
            self._log_entry(audit_entry, level="error")
            raise

    def _build_audit_entry(self, request: Request) -> Dict[str, Any]:
        """Build base audit entry from request."""
        # Generate unique request ID
        request_id = hashlib.sha256(
            f"{request.url}{time.time()}{id(request)}".encode()
        ).hexdigest()[:16]

        # Extract client info
        client_ip = (
            request.headers.get(
                "x-forwarded-for", request.client.host if request.client else "unknown"
            )
            .split(",")[0]
            .strip()
        )

        # Get user context (from auth middleware)
        user_id = getattr(request.state, "user_id", None)
        api_key_hash = None
        if "x-api-key" in request.headers:
            api_key = request.headers["x-api-key"]
            api_key_hash = hashlib.sha256(api_key.encode()).hexdigest()[:16]

        return {
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": request_id,
            "request": {
                "method": request.method,
                "path": str(request.url.path),
                "query_params": str(request.query_params),
                "client_ip": client_ip,
                "user_agent": request.headers.get("user-agent", "unknown"),
                "referer": request.headers.get("referer"),
            },
            "auth": {
                "user_id": user_id,
                "api_key_hash": api_key_hash,
                "authenticated": user_id is not None or api_key_hash is not None,
            },
            "security_flags": [],
        }

    def _check_suspicious(self, request: Request) -> list[str]:
        """Check for suspicious patterns in request."""
        flags = []

        # Check URL path
        path = str(request.url.path).lower()
        for regex in self._suspicious_regexes:
            if regex.search(path):
                flags.append(f"suspicious_pattern:{regex.pattern}")

        # Check query params
        query = str(request.query_params).lower()
        for regex in self._suspicious_regexes:
            if regex.search(query):
                flags.append(f"suspicious_query:{regex.pattern}")

        # Check headers for known attack signatures
        user_agent = request.headers.get("user-agent", "").lower()
        if "sqlmap" in user_agent or "nikto" in user_agent or "nmap" in user_agent:
            flags.append("security_scanner_detected")

        return flags

    def _log_entry(self, entry: Dict[str, Any], level: str = "info") -> None:
        """Log audit entry with appropriate level."""
        # Format as JSON for structured logging
        log_line = json.dumps(entry, default=str)

        # Determine log level based on security flags
        if entry.get("security_flags"):
            if "rate_limit_exceeded" in entry["security_flags"]:
                logger.warning(f"SECURITY: {log_line}")
            elif any("suspicious" in f for f in entry["security_flags"]):
                logger.error(f"SECURITY_ALERT: {log_line}")
            else:
                logger.warning(f"SECURITY_EVENT: {log_line}")
        else:
            if level == "error":
                logger.error(log_line)
            else:
                logger.info(log_line)


class SecurityEventLogger:
    """Helper for logging specific security events."""

    @staticmethod
    def log_auth_failure(
        user_id: Optional[str] = None, ip: Optional[str] = None, reason: str = "unknown"
    ):
        """Log authentication failure."""
        logger.warning(
            json.dumps(
                {
                    "event": "auth_failure",
                    "user_id": user_id,
                    "ip": ip,
                    "reason": reason,
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )
        )

    @staticmethod
    def log_suspicious_activity(
        activity_type: str, details: Dict[str, Any], severity: str = "medium"
    ):
        """Log suspicious activity alert."""
        log_method = logger.error if severity == "high" else logger.warning
        log_method(
            json.dumps(
                {
                    "event": "suspicious_activity",
                    "type": activity_type,
                    "severity": severity,
                    "details": details,
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )
        )

    @staticmethod
    def log_data_access(
        user_id: str, resource_type: str, resource_id: str, action: str
    ):
        """Log data access for compliance auditing."""
        logger.info(
            json.dumps(
                {
                    "event": "data_access",
                    "user_id": user_id,
                    "resource_type": resource_type,
                    "resource_id": resource_id,
                    "action": action,
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )
        )


def _get_client_ip(scope) -> str:
    for k, v in scope.get("headers", []):
        if k in (b"x-forwarded-for", b"x-real-ip"):
            return v.decode("latin-1").split(",")[0].strip()
    client = scope.get("client")
    if client:
        return client[0]
    return "unknown"


def _mask_sensitive_data(data):
    if not isinstance(data, dict):
        if isinstance(data, list):
            return [_mask_sensitive_data(item) for item in data]
        return data
    from backend.api.middleware.cache_control import SENSITIVE_FIELDS

    return {k: "***" if k in SENSITIVE_FIELDS else v for k, v in data.items()}


def _should_log_path(path: str) -> bool:
    return not any(p in path for p in ["/health", "/metrics", "/ready"])


def _get_user_id(scope) -> str:
    state = scope.get("state", {})
    if hasattr(state, "user") and isinstance(state.user, dict):
        return state.user.get("id", "anonymous")
    if isinstance(state, dict):
        user = state.get("user", {})
        return user.get("id", "anonymous")
    return "anonymous"


def _sanitize_body(body: bytes, content_type: str = "") -> dict:
    if not body:
        return {}
    if "application/json" in content_type:
        import json

        try:
            data = json.loads(body.decode("utf-8"))
            return _mask_sensitive_data(data)
        except json.JSONDecodeError:
            return {"type": "invalid-json", "size": len(body)}
    return {"type": "non-json", "size": len(body)}

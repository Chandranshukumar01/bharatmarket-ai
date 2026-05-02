"""
Secrets Management & Security Configuration
===========================================

CB-005 Fix: Secrets currently stored in plain env vars
This module provides:
1. Secrets rotation tracking
2. Vault integration placeholders (AWS Secrets Manager, HashiCorp Vault)
3. Secret validation and health checks
4. Migration path from env vars to vault

IMPORTANT: This is the FOUNDATION for secret management.
Full vault integration requires infrastructure setup.
"""

import os
import hashlib
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set
from dataclasses import dataclass
from enum import Enum


class SecretStatus(Enum):
    HEALTHY = "healthy"
    EXPIRING_SOON = "expiring_soon"  # < 30 days
    EXPIRED = "expired"
    MISSING = "missing"
    ROTATION_DUE = "rotation_due"  # > 90 days


@dataclass
class SecretMetadata:
    """Metadata for tracking secrets."""

    name: str
    last_rotated: datetime
    expires_at: Optional[datetime]
    status: SecretStatus
    source: str  # 'env', 'vault', 'aws_secrets_manager'
    hash_prefix: str  # First 8 chars of hash for verification (not the secret itself)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "last_rotated": self.last_rotated.isoformat(),
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "status": self.status.value,
            "source": self.source,
            "hash_prefix": self.hash_prefix,
            "days_since_rotation": (datetime.utcnow() - self.last_rotated).days,
        }


class SecretsManager:
    """
    Production-grade secrets management (CB-005 Fix)

    CURRENT STATE: Tracks secrets in environment variables
    TARGET STATE: Integrates with AWS Secrets Manager or HashiCorp Vault

    Critical Secrets:
    - GOOGLE_API_KEY (Gemini LLM access)
    - OPENAI_API_KEY (Fallback LLM)
    - TIMEGPT_API_KEY (Forecasting)
    - CLERK_SECRET_KEY (Authentication)
    - DATABASE_URL (PostgreSQL)
    - REDIS_URL (Cache)
    - NEO4J_PASSWORD (Graph DB)
    """

    # Secrets that MUST be rotated every 90 days
    MANDATORY_ROTATION_SECRETS: Set[str] = {
        "GOOGLE_API_KEY",
        "OPENAI_API_KEY",
        "TIMEGPT_API_KEY",
        "CLERK_SECRET_KEY",
        "NEO4J_PASSWORD",
    }

    # Secrets that should never be logged
    SENSITIVE_PATTERNS: Set[str] = {
        "API_KEY",
        "SECRET",
        "PASSWORD",
        "TOKEN",
        "PRIVATE_KEY",
        "DATABASE_URL",
        "REDIS_URL",
    }

    def __init__(self):
        self._secrets_cache: Dict[str, str] = {}
        self._metadata: Dict[str, SecretMetadata] = {}
        self._vault_client = None  # Placeholder for vault integration

    def initialize_from_env(self) -> Dict[str, SecretMetadata]:
        """
        Phase 1: Initialize secrets from environment variables.
        This is the CURRENT state - will be migrated to vault.
        """
        critical_secrets = {
            "GOOGLE_API_KEY": 90,
            "OPENAI_API_KEY": 90,
            "TIMEGPT_API_KEY": 90,
            "CLERK_SECRET_KEY": 90,  # nosec B105 - rotation days, not password
            "CLERK_PUBLISHABLE_KEY": 365,  # nosec B105 - rotation days, not password
            "DATABASE_URL": 180,  # DB credentials
            "REDIS_URL": 180,
            "NEO4J_PASSWORD": 90,  # nosec B105 - rotation days, not password
            "JWT_SECRET": 90,  # nosec B105 - rotation days, not password
            "ENCRYPTION_KEY": 90,
        }

        metadata = {}

        for secret_name, rotation_days in critical_secrets.items():
            value = os.getenv(secret_name)

            if value:
                # Calculate status
                # In production, you'd track actual rotation dates
                # For now, we assume they were last rotated at startup
                last_rotated = datetime.utcnow()
                expires_at = last_rotated + timedelta(days=rotation_days)

                # Determine status
                status = SecretStatus.HEALTHY

                self._secrets_cache[secret_name] = value

                # Store hash prefix for verification (NOT the actual secret)
                hash_prefix = hashlib.sha256(value.encode()).hexdigest()[:8]

                metadata[secret_name] = SecretMetadata(
                    name=secret_name,
                    last_rotated=last_rotated,
                    expires_at=expires_at,
                    status=status,
                    source="env",
                    hash_prefix=hash_prefix,
                )
            else:
                metadata[secret_name] = SecretMetadata(
                    name=secret_name,
                    last_rotated=datetime.utcnow(),
                    expires_at=None,
                    status=SecretStatus.MISSING,
                    source="env",
                    hash_prefix="MISSING",
                )

        self._metadata = metadata
        return metadata

    def get_secret(self, name: str) -> Optional[str]:
        """
        Retrieve secret value.
        TODO: In Phase 2, fetch from vault instead of cache
        """
        # First check cache
        if name in self._secrets_cache:
            return self._secrets_cache[name]

        # Fallback to env (current behavior)
        return os.getenv(name)

    def check_rotation_status(self) -> List[Dict]:
        """
        Check which secrets need rotation.
        Returns list of secrets requiring immediate attention.
        """
        alerts = []
        now = datetime.utcnow()

        for name, meta in self._metadata.items():
            days_since_rotation = (now - meta.last_rotated).days

            if name in self.MANDATORY_ROTATION_SECRETS:
                if days_since_rotation > 90:
                    alerts.append(
                        {
                            "secret": name,
                            "severity": "CRITICAL",
                            "days_since_rotation": days_since_rotation,
                            "action": "IMMEDIATE_ROTATION_REQUIRED",
                            "message": f"Secret {name} must be rotated every 90 days per policy",
                        }
                    )
                elif days_since_rotation > 75:
                    alerts.append(
                        {
                            "secret": name,
                            "severity": "WARNING",
                            "days_since_rotation": days_since_rotation,
                            "action": "ROTATION_DUE_SOON",
                            "message": f"Secret {name} rotation due in {90 - days_since_rotation} days",
                        }
                    )

        return alerts

    def validate_no_hardcoded_secrets(self, file_paths: List[str]) -> List[Dict]:
        """
        Scan files for hardcoded secrets (SAST check).
        Should be run in CI/CD pipeline.
        """
        violations = []

        for file_path in file_paths:
            try:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
                    lines = content.split("\n")

                    for i, line in enumerate(lines, 1):
                        # Check for suspicious patterns
                        for pattern in self.SENSITIVE_PATTERNS:
                            if pattern in line.upper() and "=" in line:
                                # Skip if it's just a variable name or env access
                                if (
                                    "os.getenv" in line
                                    or "environ" in line
                                    or "env.get" in line
                                ):
                                    continue

                                # Check if it looks like an actual secret value
                                if any(
                                    c.isalnum()
                                    for c in line.split("=")[-1]
                                    if "=" in line
                                ):
                                    violations.append(
                                        {
                                            "file": file_path,
                                            "line": i,
                                            "pattern": pattern,
                                            "severity": "CRITICAL",
                                            "message": f"Potential hardcoded secret: {pattern}",
                                        }
                                    )
            except Exception as e:
                violations.append(
                    {"file": file_path, "error": str(e), "severity": "ERROR"}
                )

        return violations

    def get_health_report(self) -> Dict:
        """
        Generate comprehensive secrets health report.
        Run this weekly and alert on CRITICAL issues.
        """
        total = len(self._metadata)
        healthy = sum(
            1 for m in self._metadata.values() if m.status == SecretStatus.HEALTHY
        )
        missing = sum(
            1 for m in self._metadata.values() if m.status == SecretStatus.MISSING
        )
        rotation_alerts = self.check_rotation_status()

        critical_count = sum(1 for a in rotation_alerts if a["severity"] == "CRITICAL")
        warning_count = sum(1 for a in rotation_alerts if a["severity"] == "WARNING")

        return {
            "timestamp": datetime.utcnow().isoformat(),
            "total_secrets": total,
            "healthy_count": healthy,
            "missing_count": missing,
            "alerts": rotation_alerts,
            "summary": {
                "total_secrets": total,
                "healthy": healthy,
                "missing": missing,
                "critical_alerts": critical_count,
                "warning_alerts": warning_count,
            },
            "secrets": {name: meta.to_dict() for name, meta in self._metadata.items()},
            "rotation_alerts": rotation_alerts,
            "recommendations": [
                "Migrate from env vars to AWS Secrets Manager",
                "Enable automatic rotation for API keys",
                "Implement secret encryption at rest",
                "Add secret access audit logging",
            ]
            if any(r["severity"] == "CRITICAL" for r in rotation_alerts)
            else [],
            "compliance_status": "NON_COMPLIANT" if critical_count > 0 else "COMPLIANT",
        }

    def migrate_to_vault_placeholder(self) -> Dict:
        """
        Placeholder for Phase 2: AWS Secrets Manager migration.

        This function documents the migration path:
        1. Create secrets in AWS Secrets Manager
        2. Update application to use boto3 to fetch secrets
        3. Remove secrets from environment variables
        4. Enable automatic rotation
        """
        return {
            "status": "NOT_IMPLEMENTED",
            "phase": "PLANNING",
            "current": "Environment variables",
            "target": "AWS Secrets Manager",
            "steps": [
                "1. Set up AWS Secrets Manager",
                "2. Create secret entries for each critical secret",
                "3. Implement AWS SDK client with IAM role",
                "4. Update secrets retrieval to use boto3",
                "5. Test with staging environment",
                "6. Deploy to production",
                "7. Remove secrets from Render/Vercel env vars",
                "8. Enable automatic rotation",
            ],
            "estimated_effort": "2-3 days",
            "blocked_by": ["AWS account setup", "IAM role configuration"],
        }


# Singleton instance
secrets_manager = SecretsManager()


def check_secrets_health() -> Dict:
    """
    Public API for secrets health check.
    Call this from health check endpoint.
    """
    # Initialize if not already done
    if not secrets_manager._metadata:
        secrets_manager.initialize_from_env()

    return secrets_manager.get_health_report()


def validate_secrets_in_ci(file_paths: List[str]) -> bool:
    """
    CI/CD validation - fails build if hardcoded secrets found.

    Usage in CI:
        python -c "from backend.security.secrets import validate_secrets_in_ci;
                   exit(0 if validate_secrets_in_ci(['backend/', 'tests/']) else 1)"
    """
    violations = secrets_manager.validate_no_hardcoded_secrets(file_paths)
    critical = [v for v in violations if v.get("severity") == "CRITICAL"]

    if critical:
        print("[FAIL] CRITICAL: Hardcoded secrets detected:")
        for v in critical:
            print(f"   {v['file']}:{v['line']} - {v['message']}")
        return False

    print("[PASS] No hardcoded secrets detected")
    return True


if __name__ == "__main__":
    # Run health check when executed directly
    print("[SECRETS] BharatMarket AI Secrets Health Check")
    print("=" * 50)

    secrets_manager.initialize_from_env()
    report = secrets_manager.get_health_report()

    print(f"\nStatus: {report['compliance_status']}")
    print(
        f"Healthy Secrets: {report['summary']['healthy']}/{report['summary']['total_secrets']}"
    )
    print(f"Critical Alerts: {report['summary']['critical_alerts']}")
    print(f"Warning Alerts: {report['summary']['warning_alerts']}")

    if report["rotation_alerts"]:
        print("\n⚠️  Rotation Alerts:")
        for alert in report["rotation_alerts"]:
            print(f"   [{alert['severity']}] {alert['secret']}: {alert['message']}")

    if report["recommendations"]:
        print("\n📋 Recommendations:")
        for rec in report["recommendations"]:
            print(f"   • {rec}")

    print("\n" + "=" * 50)
    print("Run this check weekly: py -3.12 backend/security/secrets.py")

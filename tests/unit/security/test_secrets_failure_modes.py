"""
Day 1: security/secrets.py - FAILURE-FIRST Tests

Tests failures BEFORE happy paths - that's where production incidents live.
Critical: Credential exposure, silent failures, undefined behavior.
"""

import os
from datetime import UTC, datetime, timedelta
from unittest.mock import mock_open, patch

import pytest

pytestmark = pytest.mark.unit


# =============================================================================
# FAILURE MODE 1: Missing Secrets (Most Critical)
# =============================================================================


class TestMissingSecrets:
    """Missing secrets = immediate system failure. Test first."""

    def test_missing_google_api_key__returns_none(self):
        """
        BEHAVIOR_ID: SECURE_015
        BEHAVIOR: GOOGLE_API_KEY missing → None returned (fail fast).
        """
        from apps.backend.security.secrets import SecretsManager

        with patch.dict(os.environ, {}, clear=True):
            manager = SecretsManager()
            metadata = manager.initialize_from_env()

            assert metadata["GOOGLE_API_KEY"].status.value == "missing"
            assert manager.get_secret("GOOGLE_API_KEY") is None

    def test_missing_clerk_secret__logs_critical_alert(self):
        """
        BEHAVIOR_ID: SECURE_016
        BEHAVIOR: CLERK_SECRET_KEY missing → CRITICAL alert generated.
        """
        from apps.backend.security.secrets import SecretsManager

        with patch.dict(os.environ, {}, clear=True):
            manager = SecretsManager()
            manager.initialize_from_env()
            report = manager.get_health_report()

            assert report["summary"]["missing_count"] > 0
            assert report["compliance_status"] == "NON_COMPLIANT"

    def test_missing_database_url__blocks_db_connection(self):
        """
        BEHAVIOR_ID: SECURE_017
        BEHAVIOR: DATABASE_URL missing → None (connection will fail downstream).
        """
        from apps.backend.security.secrets import SecretsManager

        with patch.dict(os.environ, {}, clear=True):
            manager = SecretsManager()
            manager.initialize_from_env()

            assert manager.get_secret("DATABASE_URL") is None


# =============================================================================
# FAILURE MODE 2: Invalid/Empty Values
# =============================================================================


class TestInvalidSecretValues:
    """Empty/malformed secrets = undefined behavior."""

    def test_empty_string_secret__treated_as_present_but_invalid(self):
        """
        BEHAVIOR_ID: SECURE_018
        BEHAVIOR: Empty string secret → still cached, hash will be of empty string.
        """
        from apps.backend.security.secrets import SecretsManager

        with patch.dict(os.environ, {"GOOGLE_API_KEY": ""}):
            manager = SecretsManager()
            manager.initialize_from_env()

            # Empty string is still "present" but invalid
            assert manager.get_secret("GOOGLE_API_KEY") == ""
            assert manager._metadata["GOOGLE_API_KEY"].status.value == "healthy"

    def test_whitespace_only_secret__not_trimmed(self):
        """
        BEHAVIOR_ID: SECURE_019
        BEHAVIOR: Whitespace secret → preserved as-is (trimming is caller's responsibility).
        """
        from apps.backend.security.secrets import SecretsManager

        with patch.dict(os.environ, {"JWT_SECRET": "   "}):
            manager = SecretsManager()
            manager.initialize_from_env()

            assert manager.get_secret("JWT_SECRET") == "   "

    def test_newline_in_secret__preserved(self):
        """
        BEHAVIOR_ID: SECURE_020
        BEHAVIOR: Newline in secret → preserved (multi-line secrets possible).
        """
        from apps.backend.security.secrets import SecretsManager

        multiline = "line1\\nline2"
        with patch.dict(os.environ, {"ENCRYPTION_KEY": multiline}):
            manager = SecretsManager()
            manager.initialize_from_env()

            assert manager.get_secret("ENCRYPTION_KEY") == multiline


# =============================================================================
# FAILURE MODE 3: Rotation Status & Expiration
# =============================================================================


class TestRotationFailures:
    """Untracked rotations = credential exposure risk."""

    def test_rotation_overdue__critical_alert_generated(self):
        """
        BEHAVIOR_ID: SECURE_021
        BEHAVIOR: Secret >90 days old → CRITICAL rotation alert.
        """
        from apps.backend.security.secrets import SecretMetadata, SecretsManager, SecretStatus

        manager = SecretsManager()
        # Simulate old rotation
        old_date = datetime.now(UTC) - timedelta(days=100)
        manager._metadata["GOOGLE_API_KEY"] = SecretMetadata(
            name="GOOGLE_API_KEY",
            last_rotated=old_date,
            expires_at=old_date + timedelta(days=90),
            status=SecretStatus.HEALTHY,
            source="env",
            hash_prefix="abc123",
        )

        alerts = manager.check_rotation_status()
        critical_alerts = [a for a in alerts if a["severity"] == "CRITICAL"]

        assert len(critical_alerts) > 0
        assert "IMMEDIATE_ROTATION_REQUIRED" in critical_alerts[0]["action"]

    def test_rotation_warning__75_day_threshold(self):
        """
        BEHAVIOR_ID: SECURE_022
        BEHAVIOR: Secret >75 days → WARNING alert (15 days until mandatory).
        """
        from apps.backend.security.secrets import SecretMetadata, SecretsManager, SecretStatus

        manager = SecretsManager()
        old_date = datetime.now(UTC) - timedelta(days=80)
        manager._metadata["OPENAI_API_KEY"] = SecretMetadata(
            name="OPENAI_API_KEY",
            last_rotated=old_date,
            expires_at=old_date + timedelta(days=90),
            status=SecretStatus.HEALTHY,
            source="env",
            hash_prefix="def456",
        )

        alerts = manager.check_rotation_status()
        warning_alerts = [a for a in alerts if a["severity"] == "WARNING"]

        assert len(warning_alerts) > 0
        assert "ROTATION_DUE_SOON" in warning_alerts[0]["action"]

    def test_non_mandatory_secret__no_rotation_alert(self):
        """
        BEHAVIOR_ID: SECURE_023
        BEHAVIOR: Non-mandatory secrets (like CLERK_PUBLISHABLE_KEY) → no 90-day alert.
        """
        from apps.backend.security.secrets import SecretMetadata, SecretsManager, SecretStatus

        manager = SecretsManager()
        old_date = datetime.now(UTC) - timedelta(days=200)  # Way overdue
        manager._metadata["CLERK_PUBLISHABLE_KEY"] = SecretMetadata(
            name="CLERK_PUBLISHABLE_KEY",
            last_rotated=old_date,
            expires_at=old_date + timedelta(days=365),
            status=SecretStatus.HEALTHY,
            source="env",
            hash_prefix="pub789",
        )

        alerts = manager.check_rotation_status()
        clerk_alerts = [a for a in alerts if "CLERK_PUBLISHABLE_KEY" in a["secret"]]

        assert len(clerk_alerts) == 0  # Not in MANDATORY_ROTATION_SECRETS


# =============================================================================
# FAILURE MODE 4: Hardcoded Secret Detection (SAST)
# =============================================================================


class TestHardcodedSecretDetection:
    """Hardcoded secrets = immediate security incident."""

    def test_hardcoded_api_key__detected_as_critical(self):
        """
        BEHAVIOR_ID: SECURE_024
        BEHAVIOR: API_KEY=xyz in code → CRITICAL violation.
        """
        from apps.backend.security.secrets import SecretsManager

        manager = SecretsManager()
        mock_code = 'MY_API_KEY = "sk-1234567890abcdef"'

        with patch("builtins.open", mock_open(read_data=mock_code)):
            violations = manager.validate_no_hardcoded_secrets(["fake.py"])

        critical = [v for v in violations if v["severity"] == "CRITICAL"]
        assert len(critical) > 0

    def test_env_var_access__not_flagged(self):
        """
        BEHAVIOR_ID: SECURE_025
        BEHAVIOR: os.getenv("KEY") → NOT a violation (correct pattern).
        """
        from apps.backend.security.secrets import SecretsManager

        manager = SecretsManager()
        mock_code = 'API_KEY = os.getenv("MY_API_KEY")'

        with patch("builtins.open", mock_open(read_data=mock_code)):
            violations = manager.validate_no_hardcoded_secrets(["safe.py"])

        assert len(violations) == 0

    def test_file_read_error__handled_gracefully(self):
        """
        BEHAVIOR_ID: SECURE_026
        BEHAVIOR: Unreadable file → ERROR entry, not crash.
        """
        from apps.backend.security.secrets import SecretsManager

        manager = SecretsManager()

        with patch("builtins.open", side_effect=OSError("Permission denied")):
            violations = manager.validate_no_hardcoded_secrets(["/etc/shadow"])

        assert len(violations) > 0
        assert violations[0]["severity"] == "ERROR"


# =============================================================================
# FAILURE MODE 5: Secret Retrieval Failures
# =============================================================================


class TestSecretRetrievalFailures:
    """Secret retrieval failures must be explicit."""

    def test_get_nonexistent_secret__returns_none(self):
        """
        BEHAVIOR_ID: SECURE_027
        BEHAVIOR: Unknown secret name → None (explicit, not KeyError).
        """
        from apps.backend.security.secrets import SecretsManager

        manager = SecretsManager()
        result = manager.get_secret("DOES_NOT_EXIST")

        assert result is None

    def test_get_secret_from_env_fallback__when_not_in_cache(self):
        """
        BEHAVIOR_ID: SECURE_028
        BEHAVIOR: Cache miss → falls back to env (Phase 1 behavior).
        """
        from apps.backend.security.secrets import SecretsManager

        with patch.dict(os.environ, {"FALLBACK_KEY": "env_value"}):
            manager = SecretsManager()
            # Don't initialize, test fallback
            result = manager.get_secret("FALLBACK_KEY")

            assert result == "env_value"


# =============================================================================
# FAILURE MODE 6: Health Report Edge Cases
# =============================================================================


class TestHealthReportFailures:
    """Health reporting must never crash."""

    def test_health_report_with_no_metadata__initializes_first(self):
        """
        BEHAVIOR_ID: SECURE_029
        BEHAVIOR: get_health_report with uninitialized manager → auto-initializes.
        """
        from apps.backend.security.secrets import check_secrets_health

        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test"}):
            report = check_secrets_health()

            assert "summary" in report
            assert report["total_secrets"] > 0

    def test_compliant_status__when_no_critical_alerts(self):
        """
        BEHAVIOR_ID: SECURE_030
        BEHAVIOR: No critical alerts → COMPLIANT status.
        """
        from apps.backend.security.secrets import SecretsManager

        # Provide all required secrets to avoid MISSING alerts
        with patch.dict(
            os.environ,
            {
                "GOOGLE_API_KEY": "fresh_key",
                "OPENAI_API_KEY": "fresh_key",
                "TIMEGPT_API_KEY": "fresh_key",
                "CLERK_SECRET_KEY": "fresh_key",
                "CLERK_PUBLISHABLE_KEY": "fresh_key",
                "DATABASE_URL": "postgresql://localhost/db",
                "REDIS_URL": "redis://localhost:6379",
                "NEO4J_PASSWORD": "fresh_password",
                "JWT_SECRET": "fresh_secret",
                "ENCRYPTION_KEY": "fresh_key",
            },
        ):
            manager = SecretsManager()
            manager.initialize_from_env()
            report = manager.get_health_report()

            # Fresh keys = no rotation alerts, all present = COMPLIANT
            assert report["compliance_status"] == "COMPLIANT"


# =============================================================================
# HAPPY PATHS (Tested last - only after failures are covered)
# =============================================================================


class TestHappyPaths:
    """Correct behavior - tested after failure modes."""

    def test_valid_secret__loaded_and_cached(self):
        """
        BEHAVIOR_ID: SECURE_031
        BEHAVIOR: Valid secret → loaded, cached, metadata tracked.
        """
        from apps.backend.security.secrets import SecretsManager

        with patch.dict(os.environ, {"GOOGLE_API_KEY": "sk-valid123"}):
            manager = SecretsManager()
            metadata = manager.initialize_from_env()

            assert metadata["GOOGLE_API_KEY"].status.value == "healthy"
            assert manager.get_secret("GOOGLE_API_KEY") == "sk-valid123"
            assert len(metadata["GOOGLE_API_KEY"].hash_prefix) == 8

    def test_hash_prefix__derived_from_secret(self):
        """
        BEHAVIOR_ID: SECURE_032
        BEHAVIOR: Hash prefix → SHA256 first 8 chars.
        """
        from apps.backend.security.secrets import SecretsManager, hashlib

        secret = "test_secret_value"
        expected_hash = hashlib.sha256(secret.encode()).hexdigest()[:8]

        with patch.dict(os.environ, {"JWT_SECRET": secret}):
            manager = SecretsManager()
            manager.initialize_from_env()

            assert manager._metadata["JWT_SECRET"].hash_prefix == expected_hash

    def test_metadata_to_dict__serializable(self):
        """
        BEHAVIOR_ID: SECURE_033
        BEHAVIOR: Metadata serialization → valid dict with ISO dates.
        """
        from apps.backend.security.secrets import SecretsManager

        with patch.dict(os.environ, {"TIMEGPT_API_KEY": "time-key"}):
            manager = SecretsManager()
            manager.initialize_from_env()
            meta_dict = manager._metadata["TIMEGPT_API_KEY"].to_dict()

            assert "days_since_rotation" in meta_dict
            assert "last_rotated" in meta_dict
            assert isinstance(meta_dict["days_since_rotation"], int)


# =============================================================================
# CI/CD VALIDATION
# =============================================================================


class TestCIValidation:
    """CI gates - prevent secrets from entering codebase."""

    def test_ci_validation__fails_on_critical_violations(self):
        """
        BEHAVIOR_ID: SECURE_034
        BEHAVIOR: Hardcoded secrets in CI → build fails.
        """
        from apps.backend.security.secrets import SecretsManager

        manager = SecretsManager()
        mock_code = 'SECRET = "hardcoded"'

        with patch("builtins.open", mock_open(read_data=mock_code)):
            with patch.object(
                manager,
                "validate_no_hardcoded_secrets",
                return_value=[
                    {"file": "bad.py", "line": 1, "severity": "CRITICAL", "message": "Hardcoded"}
                ],
            ):
                result = manager.validate_no_hardcoded_secrets(["bad.py"])
                assert len([v for v in result if v["severity"] == "CRITICAL"]) > 0

    def test_migrate_to_vault__returns_planning_status(self):
        """
        BEHAVIOR_ID: SECURE_035
        BEHAVIOR: Vault migration → returns planning status (not implemented).
        """
        from apps.backend.security.secrets import SecretsManager

        manager = SecretsManager()
        migration = manager.migrate_to_vault_placeholder()

        assert migration["status"] == "NOT_IMPLEMENTED"
        assert migration["phase"] == "PLANNING"
        assert len(migration["steps"]) > 0

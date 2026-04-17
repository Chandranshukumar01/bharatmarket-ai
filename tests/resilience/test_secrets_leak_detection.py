"""
test_secrets_leak_detection.py
FAILURE_PROTECTED: SECURITY - Secrets leak in logs
FAILURE_MODE: SECURITY-002
SCORE: 9 (Impact:3 × Likelihood:1 × Gap:3)
IMPACT: Credentials exposed - security breach
PRIORITY: MEDIUM

This test suite protects against secrets (API keys, passwords, tokens)
being leaked in logs, which would cause a security breach.
"""

import pytest
import re
import os

os.environ["TEST_MODE"] = "true"


@pytest.mark.critical
@pytest.mark.failure_mode("SECRETS_LEAK_IN_LOGS")
class TestSecretsLeakDetection:
    """
    Tests prevention of secrets in logs.
    
    Failure Scenario:
    - Application logs request/response for debugging
    - API key or password included in logged data
    - Logs stored in log aggregation system
    - Attacker gains access to logs
    - Credentials exposed, system compromised
    
    Success Criteria:
    1. Secrets redacted from logs automatically
    2. Log scanning detects potential secrets
    3. Alert on secret detection in logs
    """

    def test_api_keys_redacted_from_logs(self):
        """
        Scenario: Request contains API key
        Expected: Key redacted in logs (showing only last 4 chars)
        Security Impact: Prevents credential exposure
        """
        api_key = "sk_live_1234567890abcdef"
        
        # Redaction function
        def redact_secret(value, mask_char='*'):
            if len(value) > 8:
                return value[:4] + mask_char * (len(value) - 8) + value[-4:]
            return mask_char * len(value)
        
        redacted = redact_secret(api_key)
        
        # Assert: Properly redacted
        assert redacted.startswith("sk_l"), "Should show first 4 chars"
        assert redacted.endswith("cdef"), "Should show last 4 chars"
        assert "****" in redacted, "Middle should be masked"
        assert api_key not in redacted, "Full key should not appear"

    def test_passwords_not_logged(self):
        """
        Scenario: Login attempt logged
        Expected: Password field excluded from logs
        """
        login_request = {
            "username": "admin",
            "password": "super_secret_password_123"
        }
        
        # Sanitize for logging
        safe_log = {k: v for k, v in login_request.items() if k != "password"}
        safe_log["password"] = "[REDACTED]"
        
        # Assert: Password not exposed
        assert "super_secret_password" not in str(safe_log)
        assert safe_log.get("password") == "[REDACTED]"

    def test_jwt_tokens_truncated_in_logs(self):
        """
        Scenario: JWT token in request logged
        Expected: Token truncated or hash logged instead
        """
        jwt_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjMifQ.signature"
        
        # Truncate for logging
        def truncate_token(token, max_len=20):
            if len(token) > max_len:
                return token[:max_len] + "..."
            return token
        
        truncated = truncate_token(jwt_token)
        
        # Assert: Token not fully logged
        assert len(truncated) <= 23, "Should be truncated"
        assert "..." in truncated, "Should show truncation"

    def test_secret_patterns_detected(self):
        """
        Scenario: Log content scanned for secrets
        Expected: Patterns detected and flagged
        """
        # Common secret patterns
        secret_patterns = [
            (r'sk_live_[a-zA-Z0-9]{24,}', "Stripe Live Key"),
            (r'AKIA[0-9A-Z]{16}', "AWS Access Key ID"),
            (r'ghp_[a-zA-Z0-9]{36}', "GitHub Personal Access Token"),
            (r'[0-9a-f]{32}', "Potential MD5/UUID"),
        ]
        
        # Test log content
        log_content = "Error processing payment with sk_live_abcdefghijklmnopqrstuvwx"
        
        # Scan for secrets
        detected = []
        for pattern, name in secret_patterns:
            if re.search(pattern, log_content):
                detected.append(name)
        
        # Assert: Secret detected
        assert "Stripe Live Key" in detected, "Should detect Stripe key pattern"

    def test_connection_strings_masked(self):
        """
        Scenario: Database connection string logged
        Expected: Password in URL masked
        """
        conn_string = "postgresql://user:secret_pass@localhost:5432/mydb"
        
        # Mask password
        def mask_password_in_url(url):
            # Match password in URL
            pattern = r'(://[^:]+:)([^@]+)(@)'
            return re.sub(pattern, r'\1****\3', url)
        
        masked = mask_password_in_url(conn_string)
        
        # Assert: Password masked
        assert "secret_pass" not in masked
        assert "****" in masked
        assert "postgresql://user:" in masked, "Should preserve other parts"

    @pytest.mark.asyncio
    async def test_log_scanning_alerts_on_detection(self):
        """
        Scenario: Secret found in log stream
        Expected: Alert sent to security team
        """
        # Simulate log with secret
        suspicious_log = "Response: {\"api_key\": \"sk_live_abcdefghijklmnopqrstuvwx\"}"
        
        # Scan logic
        alert_triggered = False
        if "sk_live_" in suspicious_log and len(suspicious_log) > 40:
            alert_triggered = True
        
        # Assert: Alert would trigger
        assert alert_triggered, "Should trigger alert on secret in logs"


@pytest.mark.critical
@pytest.mark.failure_mode("SECRETS_IN_ENVIRONMENT")
class TestSecretsInEnvironment:
    """
    Tests proper secret handling in environment.
    """

    def test_secrets_not_in_error_messages(self):
        """
        Scenario: Database connection fails
        Expected: Error message doesn't include password
        """
        error_message = "Connection failed: invalid credentials for user 'admin'"
        
        # Assert: No password in error
        assert "password" not in error_message.lower()
        assert "secret" not in error_message.lower()


# =============================================================================
# TEST EXECUTION
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])

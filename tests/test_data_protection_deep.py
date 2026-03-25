"""
Deep tests for Data Protection - PII Masking & Cryptographic Safety.

Paradigm: Behavioral confidence testing with AAA pattern.
Coverage Goal: 100% for data_protection.py
"""

import pytest
import base64
import os
from unittest.mock import patch
from cryptography.fernet import Fernet
from backend.services.data_protection import (
    DataEncryption,
    PIIProtector,
    SecureHasher,
)


# =============================================================================
# Test 1: Fernet Encryption Roundtrip Stability
# =============================================================================

def test_fernet_encryption_roundtrip_stability():
    """
    Verify encrypt/decrypt maintains data integrity.
    """
    # Arrange
    key = Fernet.generate_key()
    encryption = DataEncryption(key=key)
    original_data = "Sensitive customer data: email@test.com, phone: +91-98765-43210"
    
    # Act
    encrypted = encryption.encrypt(original_data)
    decrypted = encryption.decrypt(encrypted)
    
    # Assert
    assert decrypted == original_data, "Decrypted data should match original"
    assert encrypted != original_data, "Encrypted data should be different from original"
    assert isinstance(encrypted, str), "Encrypted output should be string"


def test_fernet_encryption_deterministic_with_same_key():
    """
    Verify same data + same key produces consistent encryption.
    """
    # Arrange
    key = Fernet.generate_key()
    encryption = DataEncryption(key=key)
    data = "Test data"
    
    # Act
    encrypted1 = encryption.encrypt(data)
    encrypted2 = encryption.encrypt(data)
    
    # Assert
    # Fernet uses random IV, so encrypted values differ, but both decrypt to same data
    decrypted1 = encryption.decrypt(encrypted1)
    decrypted2 = encryption.decrypt(encrypted2)
    assert decrypted1 == decrypted2 == data


def test_fernet_different_keys_produce_different_ciphertexts():
    """
    Verify different keys produce different encrypted outputs.
    """
    # Arrange
    key1 = Fernet.generate_key()
    key2 = Fernet.generate_key()
    encryption1 = DataEncryption(key=key1)
    encryption2 = DataEncryption(key=key2)
    data = "Test data"
    
    # Act
    encrypted1 = encryption1.encrypt(data)
    encrypted2 = encryption2.encrypt(data)
    
    # Assert
    assert encrypted1 != encrypted2, "Different keys should produce different ciphertexts"
    
    # Verify cross-decryption fails
    with pytest.raises(Exception):
        encryption1.decrypt(encrypted2)


def test_data_encryption_with_provided_key():
    """
    Verify DataEncryption accepts provided key parameter.
    """
    # Arrange
    key = Fernet.generate_key()
    
    # Act
    encryption = DataEncryption(key=key)
    
    # Assert
    assert encryption.fernet is not None
    test_data = "test"
    encrypted = encryption.encrypt(test_data)
    decrypted = encryption.decrypt(encrypted)
    assert decrypted == test_data


# =============================================================================
# Test 2: PII Masking - Email
# =============================================================================

def test_pii_mask_email_standard_format():
    """
    Verify email masking for standard format addresses.
    """
    # Arrange
    protector = PIIProtector()
    
    # Act & Assert - implementation masks all but first and last char
    result = protector.mask_email("user@example.com")
    # Expected: u**r@example.com (first + ** + last + @domain)
    assert result.startswith("u")
    assert result.endswith("r@example.com")
    assert "***" in result or "**" in result


def test_pii_mask_email_short_local_part():
    """
    Verify email masking handles short local parts correctly.
    """
    # Arrange
    protector = PIIProtector()
    
    # Act & Assert
    assert protector.mask_email("a@b.com") == "*@b.com"
    assert protector.mask_email("ab@c.com") == "**@c.com"


def test_pii_mask_email_long_local_part():
    """
    Verify email masking for long local part addresses.
    """
    # Arrange
    protector = PIIProtector()
    
    # Act
    result = protector.mask_email("verylongusername@example.com")
    
    # Assert
    assert result.startswith("v")
    assert result.endswith("e@example.com")
    assert "***" in result


def test_pii_mask_email_invalid_format():
    """
    Verify email masking handles invalid email gracefully.
    """
    # Arrange
    protector = PIIProtector()
    
    # Act & Assert
    assert protector.mask_email("not-an-email") == "not-an-email"
    assert protector.mask_email("") == ""


# =============================================================================
# Test 3: PII Masking - Phone
# =============================================================================

def test_pii_mask_phone_standard_10_digit():
    """
    Verify phone masking for standard 10-digit numbers.
    """
    # Arrange
    protector = PIIProtector()
    
    # Act & Assert
    assert protector.mask_phone("9876543210") == "98****3210"
    assert protector.mask_phone("+91-98765-43210") == "91****3210"


def test_pii_mask_phone_international_formats():
    """
    Verify phone masking for various international formats.
    """
    # Arrange
    protector = PIIProtector()
    
    # Act & Assert
    # US format
    assert protector.mask_phone("+1-555-123-4567") == "15****4567"
    # UK format
    assert protector.mask_phone("+44-7700-900123") == "44****0123"
    # With spaces
    assert protector.mask_phone("+91 98765 43210") == "91****3210"
    # With dashes
    assert protector.mask_phone("987-654-3210") == "98****3210"


def test_pii_mask_phone_short_number():
    """
    Verify phone masking for short numbers.
    """
    # Arrange
    protector = PIIProtector()
    
    # Act & Assert
    assert protector.mask_phone("12345") == "*****"
    assert protector.mask_phone("123") == "***"


def test_pii_mask_phone_with_non_digits():
    """
    Verify phone masking strips non-digit characters.
    """
    # Arrange
    protector = PIIProtector()
    
    # Act
    result = protector.mask_phone("(+91) 98765-43210 ext. 123")
    
    # Assert - extracts digits and masks (first 2, ****, last 4)
    # Digits: 919876543210123
    assert len(result) == 10  # Always returns 10 chars
    assert result[2:6] == "****"  # Middle masked


# =============================================================================
# Test 4: PII Masking - Credit Card
# =============================================================================

def test_pii_mask_credit_card_standard():
    """
    Verify credit card masking shows only last 4 digits.
    """
    # Arrange
    protector = PIIProtector()
    
    # Act & Assert
    assert protector.mask_credit_card("1234567890123456") == "************3456"
    assert protector.mask_credit_card("4111-1111-1111-1111") == "************1111"


def test_pii_mask_credit_card_with_spaces():
    """
    Verify credit card masking handles spaced formats.
    """
    # Arrange
    protector = PIIProtector()
    
    # Act
    result = protector.mask_credit_card("4111 1111 1111 1234")
    
    # Assert
    assert result.endswith("1234")
    assert result.count("*") == 12


def test_pii_mask_credit_card_short():
    """
    Verify credit card masking for short numbers.
    """
    # Arrange
    protector = PIIProtector()
    
    # Act & Assert
    assert protector.mask_credit_card("123") == "***"
    assert protector.mask_credit_card("1234") == "1234"  # Exactly 4 digits


def test_pii_mask_credit_card_amex_format():
    """
    Verify credit card masking for Amex format (15 digits).
    """
    # Arrange
    protector = PIIProtector()
    
    # Act
    result = protector.mask_credit_card("371449635398431")
    
    # Assert
    assert result == "***********8431"


# =============================================================================
# Test 5: Dictionary Sanitization
# =============================================================================

def test_sanitize_for_logs_masks_email_keys():
    """
    Verify sanitize_for_logs masks email fields.
    """
    # Arrange
    data = {
        "user_email": "test@example.com",
        "name": "John Doe",
        "phone_number": "+91-98765-43210"
    }
    
    # Act
    result = PIIProtector.sanitize_for_logs(data)
    
    # Assert
    assert "user_email" in result
    assert "***" in result["user_email"] or "*" in result["user_email"]
    assert result["name"] == "John Doe"  # Not masked
    assert "****" in result["phone_number"]


def test_sanitize_for_logs_masks_password_keys():
    """
    Verify sanitize_for_logs masks password/secret/token fields.
    """
    # Arrange
    data = {
        "password": "supersecret123",
        "api_key": "sk-abc123xyz",
        "secret_token": "bearer_token_here",
        "user_name": "John"
    }
    
    # Act
    result = PIIProtector.sanitize_for_logs(data)
    
    # Assert
    assert result["password"] == "*" * len("supersecret123")
    assert result["api_key"] == "*" * len("sk-abc123xyz")
    assert result["secret_token"] == "*" * len("bearer_token_here")
    assert result["user_name"] == "John"  # Not masked


def test_sanitize_for_logs_handles_non_string_values():
    """
    Verify sanitize_for_logs handles non-string values gracefully.
    """
    # Arrange
    data = {
        "email": "test@example.com",
        "count": 42,
        "active": True,
        "nested": {"key": "value"}
    }
    
    # Act
    result = PIIProtector.sanitize_for_logs(data)
    
    # Assert
    assert result["email"] != "test@example.com"  # Masked
    assert result["count"] == 42  # Unchanged
    assert result["active"] is True  # Unchanged
    assert result["nested"] == {"key": "value"}  # Unchanged


def test_sanitize_for_logs_empty_dict():
    """
    Verify sanitize_for_logs handles empty dictionary.
    """
    # Arrange
    data = {}
    
    # Act
    result = PIIProtector.sanitize_for_logs(data)
    
    # Assert
    assert result == {}


# =============================================================================
# Test 6: Secure Hasher - PBKDF2
# =============================================================================

def test_secure_hasher_hash_includes_salt():
    """
    Verify hash output includes salt prefix.
    """
    # Arrange
    hasher = SecureHasher()
    
    # Act
    hashed = hasher.hash_sensitive_data("test data")
    
    # Assert
    assert ":" in hashed, "Hash should contain salt:data format"
    parts = hashed.split(":")
    assert len(parts) == 2, "Hash should have exactly 2 parts"


def test_secure_hasher_deterministic_with_same_salt():
    """
    Verify same data + same salt produces same hash.
    """
    # Arrange
    hasher = SecureHasher()
    data = "test data"
    salt = os.urandom(16)
    
    # Act
    hash1 = hasher.hash_sensitive_data(data, salt=salt)
    hash2 = hasher.hash_sensitive_data(data, salt=salt)
    
    # Assert
    assert hash1 == hash2, "Same data + same salt should produce same hash"


def test_secure_hasher_unique_per_input():
    """
    Verify different inputs produce different hashes.
    """
    # Arrange
    hasher = SecureHasher()
    
    # Act
    hash1 = hasher.hash_sensitive_data("data1")
    hash2 = hasher.hash_sensitive_data("data2")
    
    # Assert
    assert hash1 != hash2, "Different inputs should produce different hashes"


def test_secure_hasher_auto_generates_salt():
    """
    Verify hasher auto-generates salt when not provided.
    """
    # Arrange
    hasher = SecureHasher()
    
    # Act
    hash1 = hasher.hash_sensitive_data("test")
    hash2 = hasher.hash_sensitive_data("test")
    
    # Assert
    # Should be different because different random salts
    assert hash1 != hash2, "Auto-generated salts should be unique"


def test_secure_hasher_verify_correct_data():
    """
    Verify hash verification with correct data returns True.
    """
    # Arrange
    hasher = SecureHasher()
    data = "sensitive data"
    hashed = hasher.hash_sensitive_data(data)
    
    # Act
    is_valid = hasher.verify_hash(data, hashed)
    
    # Assert
    assert is_valid is True


def test_secure_hasher_verify_incorrect_data():
    """
    Verify hash verification with wrong data returns False.
    """
    # Arrange
    hasher = SecureHasher()
    data = "sensitive data"
    hashed = hasher.hash_sensitive_data(data)
    
    # Act
    is_valid = hasher.verify_hash("wrong data", hashed)
    
    # Assert
    assert is_valid is False


def test_secure_hasher_verify_malformed_hash():
    """
    Verify hash verification handles malformed hash gracefully.
    """
    # Arrange
    hasher = SecureHasher()
    
    # Act & Assert
    assert hasher.verify_hash("data", "invalid-hash") is False
    assert hasher.verify_hash("data", "") is False
    assert hasher.verify_hash("data", "no-colon-here") is False


def test_secure_hasher_pbkdf2_iterations_100k():
    """
    Verify PBKDF2 uses 100,000 iterations (OWASP recommended minimum).
    """
    # Arrange
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives import hashes
    
    # Act - Verify the iteration count in the actual implementation
    # by checking that the code uses 100000
    import inspect
    source = inspect.getsource(SecureHasher.hash_sensitive_data)
    
    # Assert
    assert "100000" in source or "100_000" in source, "Should use 100k iterations"


# =============================================================================
# Test 7: DataEncryption Dictionary Operations
# =============================================================================

def test_encrypt_dict_encrypts_sensitive_fields():
    """
    Verify encrypt_dict encrypts sensitive fields only.
    """
    # Arrange
    key = Fernet.generate_key()
    encryption = DataEncryption(key=key)
    data = {
        "password": "secret123",
        "email": "test@example.com",
        "name": "John Doe",
        "api_key": "sk-abc123",
        "public_id": "pub_12345"
    }
    
    # Act
    encrypted = encryption.encrypt_dict(data)
    
    # Assert
    assert encrypted["password"] != "secret123"
    assert encrypted["email"] != "test@example.com"
    assert encrypted["api_key"] != "sk-abc123"
    assert encrypted["name"] == "John Doe"  # Not sensitive
    assert encrypted["public_id"] == "pub_12345"  # Not sensitive


def test_encrypt_dict_handles_non_string_values():
    """
    Verify encrypt_dict handles non-string values.
    """
    # Arrange
    key = Fernet.generate_key()
    encryption = DataEncryption(key=key)
    data = {
        "password": "secret",
        "count": 42,
        "active": True,
        "items": ["a", "b", "c"]
    }
    
    # Act
    encrypted = encryption.encrypt_dict(data)
    
    # Assert
    assert encrypted["password"] != "secret"
    assert encrypted["count"] == 42  # Unchanged
    assert encrypted["active"] is True  # Unchanged
    assert encrypted["items"] == ["a", "b", "c"]  # Unchanged


def test_is_sensitive_detects_patterns():
    """
    Verify _is_sensitive detects various sensitive field patterns.
    """
    # Arrange
    encryption = DataEncryption(key=Fernet.generate_key())
    
    # Act & Assert
    assert encryption._is_sensitive("password") is True
    assert encryption._is_sensitive("api_key") is True
    assert encryption._is_sensitive("secret_token") is True
    assert encryption._is_sensitive("credit_card") is True
    assert encryption._is_sensitive("email_address") is True
    assert encryption._is_sensitive("phone_number") is True
    assert encryption._is_sensitive("user_name") is False
    assert encryption._is_sensitive("public_id") is False


# =============================================================================
# Test 8: Integration & Edge Cases
# =============================================================================

def test_full_pii_workflow():
    """
    Verify end-to-end PII protection workflow.
    """
    # Arrange
    hasher = SecureHasher()
    protector = PIIProtector()
    
    sensitive_data = {
        "email": "customer@example.com",
        "phone": "+91-98765-43210",
        "ssn": "123-45-6789",
        "password": "user_password"
    }
    
    # Act
    # Step 1: Hash SSN
    hashed_ssn = hasher.hash_sensitive_data(sensitive_data["ssn"])
    
    # Step 2: Mask for logs
    masked = protector.sanitize_for_logs(sensitive_data)
    
    # Step 3: Verify hash
    ssn_valid = hasher.verify_hash(sensitive_data["ssn"], hashed_ssn)
    
    # Assert
    assert ssn_valid is True
    assert "***" in masked["email"] or masked["email"] != sensitive_data["email"]
    assert "****" in masked["phone"]
    assert masked["password"] == "*" * len(sensitive_data["password"])


def test_encrypt_empty_string():
    """
    Verify encryption handles empty string.
    """
    # Arrange
    key = Fernet.generate_key()
    encryption = DataEncryption(key=key)
    
    # Act
    encrypted = encryption.encrypt("")
    decrypted = encryption.decrypt(encrypted)
    
    # Assert
    assert decrypted == ""


def test_encrypt_unicode_data():
    """
    Verify encryption handles Unicode characters.
    """
    # Arrange
    key = Fernet.generate_key()
    encryption = DataEncryption(key=key)
    unicode_data = "Hello 世界 🌍 नमस्ते"
    
    # Act
    encrypted = encryption.encrypt(unicode_data)
    decrypted = encryption.decrypt(encrypted)
    
    # Assert
    assert decrypted == unicode_data


def test_phone_masking_various_international():
    """
    Comprehensive phone masking test for international formats.
    """
    # Arrange
    protector = PIIProtector()
    
    test_cases = [
        ("+1-555-123-4567", "15****4567"),    # US
        ("+44 7700 900123", "44****0123"),    # UK
        ("+91 98765 43210", "91****3210"),    # India
        ("+86 138 1234 5678", "86****5678"),  # China
        ("9876543210", "98****3210"),         # Plain 10-digit
        ("+33 1 23 45 67 89", "33****6789"),  # France
    ]
    
    for phone_input, expected_pattern in test_cases:
        # Act
        result = protector.mask_phone(phone_input)
        
        # Assert - verify pattern matches (first 2, ****, last 4)
        assert len(result) == 10, f"Phone mask should be 10 chars for {phone_input}"
        assert result[2:6] == "****", f"Middle should be masked for {phone_input}"
        assert result[-4:] == expected_pattern[-4:], f"Last 4 should match for {phone_input}"

"""Unit tests for Data Protection Service."""

import pytest
import os
import base64
from unittest.mock import patch

from apps.backend.services.data_protection import (
    DataEncryption,
    PIIProtector,
    SecureHasher
)

# --- DataEncryption Tests ---

@pytest.fixture
def crypto():
    # Use a fixed key or let it autogenerate
    return DataEncryption()


def test_encrypt_decrypt_string(crypto):
    """Test standard string encryption."""
    original = "secret_password_123"
    encrypted = crypto.encrypt(original)
    
    assert encrypted != original
    assert crypto.decrypt(encrypted) == original


def test_encrypt_dict(crypto):
    """Test dictionary encryption targeting sensitive fields."""
    data = {
        "name": "John Doe",
        "email": "john@example.com",
        "password": "supersecret",
        "age": 30,  # non-string
        "api_key": "abc-123-xyz"
    }
    
    encrypted_dict = crypto.encrypt_dict(data)
    
    # Non-sensitive / Non-strings stay the same
    assert encrypted_dict["name"] == "John Doe"
    assert encrypted_dict["age"] == 30
    
    # Sensitive strings get encrypted
    assert encrypted_dict["email"] != "john@example.com"
    assert encrypted_dict["password"] != "supersecret"
    assert encrypted_dict["api_key"] != "abc-123-xyz"
    
    # We can decrypt them back
    assert crypto.decrypt(encrypted_dict["password"]) == "supersecret"


def test_data_encryption_with_env_key():
    """Test initialization with ENCRYPTION_KEY from environment."""
    from cryptography.fernet import Fernet
    test_key = Fernet.generate_key().decode()
    
    with patch.dict(os.environ, {"ENCRYPTION_KEY": test_key}):
        env_crypto = DataEncryption()
        text = env_crypto.encrypt("hello")
        assert env_crypto.decrypt(text) == "hello"


def test_data_encryption_with_explicit_key():
    """Test initialization with explicit key."""
    from cryptography.fernet import Fernet
    test_key = Fernet.generate_key()
    
    explicit_crypto = DataEncryption(key=test_key)
    text = explicit_crypto.encrypt("hello")
    assert explicit_crypto.decrypt(text) == "hello"


# --- PIIProtector Tests ---

def test_mask_email():
    assert PIIProtector.mask_email("user@example.com") == "u**r@example.com"
    assert PIIProtector.mask_email("ab@domain.com") == "**@domain.com"
    assert PIIProtector.mask_email("invalid-email") == "invalid-email"


def test_mask_phone():
    assert PIIProtector.mask_phone("+91-9876543210") == "91****3210"
    assert PIIProtector.mask_phone("12345") == "*****"


def test_mask_credit_card():
    assert PIIProtector.mask_credit_card("1234-5678-9012-3456") == "************3456"
    assert PIIProtector.mask_credit_card("123") == "***"


def test_sanitize_for_logs():
    data = {
        "user_email": "test@test.com",
        "user_phone": "9876543210",
        "card_number": "1111222233334444",
        "db_password": "mypassword123",
        "public_bio": "Hello world",
        "age": 25
    }
    
    clean = PIIProtector.sanitize_for_logs(data)
    
    assert clean["user_email"] == "t**t@test.com"
    assert clean["user_phone"] == "98****3210"
    assert clean["card_number"] == "************4444"
    assert clean["db_password"] == "*************"  # 13 chars
    assert clean["public_bio"] == "Hello world"
    assert clean["age"] == 25


# --- SecureHasher Tests ---

def test_hash_sensitive_data():
    password = "SecurePassword123"
    hashed = SecureHasher.hash_sensitive_data(password)
    
    assert ":" in hashed
    assert hashed != password
    assert SecureHasher.verify_hash(password, hashed)
    assert not SecureHasher.verify_hash("WrongPassword", hashed)


def test_verify_hash_invalid_format():
    assert not SecureHasher.verify_hash("password", "invalid_hash_format")


def test_verify_hash_exception_handling():
    # Provide a hash that looks valid but uses an invalid salt base64
    invalid_b64 = "!!invalid!!:validkey"
    assert not SecureHasher.verify_hash("password", invalid_b64)

"""Tests for Indian business compliance validators.
Pure functions - no mocking needed. All ~50 tests should pass instantly.
"""

import pytest

from apps.backend.domain.validators import (
    validate_aadhaar,
    validate_gst,
    validate_ifsc,
    validate_pan,
    validate_phone,
    validate_pincode,
)


class TestGSTValidation:
    @pytest.mark.parametrize(
        "gst",
        [
            "22AAAAA0000A1Z5",
            "07AABCU9603R1ZX",
            "29AABCF1597H1ZT",
            "27AAPFU0939F1ZV",
        ],
    )
    def test_valid_gst(self, gst):
        assert validate_gst(gst) is True

    @pytest.mark.parametrize(
        "gst",
        [
            "",
            None,
            "INVALID",
            "00AAAAA0000A1Z5",
            "38AAAAA0000A1Z5",
            "22AAAAA0000A1Z",
            "22AAAAA0000A1Z55",
            "22AAAAA0000A0Z5",
        ],
    )
    def test_invalid_gst(self, gst):
        assert validate_gst(gst) is False

    def test_gst_strips_whitespace(self):
        assert validate_gst("  22AAAAA0000A1Z5  ") is True


class TestPANValidation:
    @pytest.mark.parametrize(
        "pan",
        [
            "ABCDE1234F",
            "AAAPZ4286R",
            "AABCU9603R",
            "BSRTT2286Q",
        ],
    )
    def test_valid_pan(self, pan):
        assert validate_pan(pan) is True

    @pytest.mark.parametrize(
        "pan",
        [
            "",
            None,
            "ABCDE123F",
            "ABCDE12345F",
            "1BCDE1234F",
            "ABCD1234F",
        ],
    )
    def test_invalid_pan(self, pan):
        assert validate_pan(pan) is False

    def test_pan_case_normalized(self):
        assert validate_pan("abcde1234f") is True


class TestPhoneValidation:
    @pytest.mark.parametrize(
        "phone",
        [
            "9876543210",
            "7890123456",
            "6012345678",
            "8123456789",
            "+919876543210",
            "919876543210",
            "98765 43210",
            "98765-43210",
        ],
    )
    def test_valid_phone(self, phone):
        assert validate_phone(phone) is True

    @pytest.mark.parametrize(
        "phone",
        [
            "",
            None,
            "1234567890",
            "5555555555",
            "987654321",
            "98765432101",
            "abcdefghij",
            "+11234567890",
        ],
    )
    def test_invalid_phone(self, phone):
        assert validate_phone(phone) is False

    def test_phone_dot_separator(self):
        assert validate_phone("98765.43210") is True


class TestAadhaarValidation:
    @pytest.mark.parametrize(
        "aadhaar",
        [
            "234123412346",
            "888811112222",
            "999999999999",
            "9999 9999 9999",
        ],
    )
    def test_valid_aadhaar(self, aadhaar):
        assert validate_aadhaar(aadhaar) is True

    @pytest.mark.parametrize(
        "aadhaar",
        [
            "",
            None,
            "012345678901",
            "123456789012",
            "12345678901",
            "1234567890123",
            "abcdefghijkl",
        ],
    )
    def test_invalid_aadhaar(self, aadhaar):
        assert validate_aadhaar(aadhaar) is False


class TestPincodeValidation:
    @pytest.mark.parametrize(
        "pin",
        [
            "110001",
            "400001",
            "560001",
            "302001",
            "226010",
        ],
    )
    def test_valid_pincode(self, pin):
        assert validate_pincode(pin) is True

    @pytest.mark.parametrize(
        "pin",
        [
            "",
            None,
            "012345",
            "11000",
            "1100011",
            "11000A",
        ],
    )
    def test_invalid_pincode(self, pin):
        assert validate_pincode(pin) is False


class TestIFSCValidation:
    @pytest.mark.parametrize(
        "ifsc",
        [
            "SBIN0001234",
            "HDFC0001234",
            "ICIC0001234",
            "AXIS0001234",
        ],
    )
    def test_valid_ifsc(self, ifsc):
        assert validate_ifsc(ifsc) is True

    @pytest.mark.parametrize(
        "ifsc",
        [
            "",
            None,
            "SBI0001234",
            "SBIN1001234",
            "SBIN000123",
        ],
    )
    def test_invalid_ifsc(self, ifsc):
        assert validate_ifsc(ifsc) is False

    def test_ifsc_case_normalized(self):
        assert validate_ifsc("sbin0001234") is True

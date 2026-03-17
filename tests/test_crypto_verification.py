"""Tests for cryptographic/signature verification."""
import pytest

from app.crypto_verification import verify_pdf_signatures


def test_verify_unsigned_pdf(sample_pdf_path):
    result = verify_pdf_signatures(sample_pdf_path)
    assert result.is_signed is False
    assert result.signature_valid is None
    assert len(result.findings) >= 1
    assert any("not digitally signed" in f.message.lower() or "not signed" in f.message.lower() for f in result.findings)


def test_verify_missing_file(missing_pdf_path):
    result = verify_pdf_signatures(missing_pdf_path)
    assert len(result.findings) >= 1
    assert result.findings[0].severity.value == "error"
    assert result.is_signed is False

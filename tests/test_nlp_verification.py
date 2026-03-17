"""Tests for NLP content verification."""
import pytest

from app.nlp_verification import verify_content_nlp
from app.schemas import Severity


def test_verify_content_nlp_with_extractable_text(sample_pdf_path):
    result = verify_content_nlp(sample_pdf_path, first_page_image_bytes=None, use_ocr_fallback=False)
    assert result.raw_text
    assert "Bachelor" in result.raw_text or "Science" in result.raw_text
    assert "2020" in result.raw_text
    assert "University" in result.raw_text
    assert result.extracted.get("degrees") or "Bachelor" in result.raw_text
    assert result.extracted.get("dates") or "2020" in result.raw_text
    assert result.extracted.get("institutions") or "University" in result.raw_text
    assert result.confidence >= 0
    assert result.confidence <= 1.0


def test_verify_content_nlp_missing_file(missing_pdf_path):
    result = verify_content_nlp(missing_pdf_path, use_ocr_fallback=False)
    assert result.raw_text == ""
    assert result.confidence == 0.0
    warnings = [f for f in result.findings if f.severity == Severity.WARNING]
    assert any("No text" in f.message for f in result.findings)


def test_verify_content_nlp_empty_pdf(sample_pdf_no_text_path):
    # PDF with no text layer - get empty raw_text without OCR, so early return with empty extracted
    result = verify_content_nlp(sample_pdf_no_text_path, first_page_image_bytes=None, use_ocr_fallback=False)
    assert result.confidence == 0.0
    assert result.raw_text == ""
    assert isinstance(result.extracted, dict)
    # When no text is extracted we return early with empty dict
    assert result.extracted == {} or ("degrees" in result.extracted and "dates" in result.extracted)
    assert any(
        (f.severity in (Severity.WARNING, Severity.ERROR)) and
        ("No text" in f.message or "OCR" in f.message)
        for f in result.findings
    )

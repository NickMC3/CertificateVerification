"""Tests for PDF metadata and structure analysis."""
import pytest

from app.pdf_analysis import analyze_pdf_metadata, get_pdf_first_page_image
from app.schemas import Severity


def test_analyze_pdf_metadata_success(sample_pdf_path):
    result = analyze_pdf_metadata(sample_pdf_path)
    assert result.page_count == 1
    assert result.has_creation_date is True
    assert result.has_modification_date is True
    assert result.creation_equals_modification is True
    assert result.producer == "PyMuPDF"
    assert result.creator == "Test"
    assert "creationDate" in result.metadata or len(result.metadata) >= 1
    # Should not have error findings for a valid PDF
    errors = [f for f in result.findings if f.severity == Severity.ERROR]
    assert len(errors) == 0


def test_analyze_pdf_metadata_missing_file(missing_pdf_path):
    result = analyze_pdf_metadata(missing_pdf_path)
    assert len(result.findings) >= 1
    assert result.findings[0].severity == Severity.ERROR
    assert "not found" in result.findings[0].message.lower() or "not found" in (result.findings[0].detail or "").lower()


def test_get_pdf_first_page_image_success(sample_pdf_path):
    img_bytes = get_pdf_first_page_image(sample_pdf_path)
    assert img_bytes is not None
    assert len(img_bytes) > 0
    assert img_bytes[:8] == b"\x89PNG\r\n\x1a\n"  # PNG magic


def test_get_pdf_first_page_image_missing(missing_pdf_path):
    assert get_pdf_first_page_image(missing_pdf_path) is None

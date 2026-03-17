"""Pytest fixtures: sample PDF and temp paths."""
from pathlib import Path

import pytest


@pytest.fixture
def sample_pdf_path(tmp_path):
    """Create a minimal single-page PDF with degree-like text (extractable, no OCR needed)."""
    import fitz
    path = tmp_path / "sample_certificate.pdf"
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    text = (
        "Bachelor of Science (Honours)\n"
        "University of Example\n\n"
        "This is to certify that Jane Doe has been awarded the degree.\n"
        "Date: 15 July 2020\n"
        "Graduation Year: 2020"
    )
    page.insert_text((72, 200), text, fontsize=12)
    doc.set_metadata({
        "producer": "PyMuPDF",
        "creator": "Test",
        "creationDate": "D:20200601120000",
        "modDate": "D:20200601120000",
    })
    doc.save(path)
    doc.close()
    return path


@pytest.fixture
def sample_pdf_no_text_path(tmp_path):
    """Create a PDF with no extractable text (image-only simulation: empty text layer)."""
    import fitz
    path = tmp_path / "image_only.pdf"
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    # No insert_text - page has no text layer
    doc.set_metadata({"producer": "Unknown", "creationDate": "D:20200101000000"})
    doc.save(path)
    doc.close()
    return path


@pytest.fixture
def missing_pdf_path(tmp_path):
    """Path to a file that does not exist."""
    return tmp_path / "does_not_exist.pdf"


@pytest.fixture
def sample_pdf_future_year_path(tmp_path):
    """Create a PDF that contains a far future year (e.g. 2099) to validate suspicion logic."""
    import fitz
    path = tmp_path / "future_year.pdf"
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    text = (
        "Bachelor of Science\n"
        "University of Example\n\n"
        "Date: 01 January 2099\n"
    )
    page.insert_text((72, 200), text, fontsize=12)
    doc.save(path)
    doc.close()
    return path

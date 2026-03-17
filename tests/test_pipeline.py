"""Tests for the full verification pipeline."""
import pytest

from app.pipeline import run_verification
from app.schemas import VerificationReport, Severity


def test_run_verification_full(sample_pdf_path):
    report = run_verification(sample_pdf_path, run_forensics=True, run_crypto=True)
    assert isinstance(report, VerificationReport)
    assert report.pdf_metadata is not None
    assert report.nlp is not None
    assert report.image_forensics is not None
    assert report.crypto is not None
    report.collect_findings()
    assert len(report.all_findings) >= 1
    assert report.pdf_metadata.page_count == 1
    assert report.nlp.confidence >= 0
    assert report.verdict is not None
    assert report.confidence >= 0 and report.confidence <= 100


def test_run_verification_no_forensics(sample_pdf_path):
    report = run_verification(sample_pdf_path, run_forensics=False, run_crypto=True)
    assert report.pdf_metadata is not None
    assert report.nlp is not None
    assert report.image_forensics is None
    assert report.crypto is not None


def test_run_verification_no_crypto(sample_pdf_path):
    report = run_verification(sample_pdf_path, run_forensics=True, run_crypto=False)
    assert report.crypto is None
    assert report.pdf_metadata is not None
    assert report.image_forensics is not None


def test_future_year_is_suspicious(sample_pdf_future_year_path):
    report = run_verification(sample_pdf_future_year_path, run_forensics=False, run_crypto=False)
    assert report.nlp is not None
    years = report.nlp.extracted.get("years") or []
    assert 2099 in years
    # A far-future year should never be marked genuine
    assert report.verdict.value != "genuine"

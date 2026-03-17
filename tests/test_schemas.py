"""Tests for schema models (no PDF/OCR deps)."""
import pytest

from app.schemas import (
    Severity,
    Finding,
    PdfMetadataResult,
    NlpVerificationResult,
    VerificationReport,
)


def test_severity_values():
    assert Severity.INFO.value == "info"
    assert Severity.WARNING.value == "warning"
    assert Severity.ERROR.value == "error"
    assert Severity.SUCCESS.value == "success"


def test_finding_dataclass():
    f = Finding(pillar="pdf_metadata", severity=Severity.WARNING, message="Test", detail="x")
    assert f.pillar == "pdf_metadata"
    assert f.severity == Severity.WARNING
    assert f.data is None


def test_pdf_metadata_result_defaults():
    r = PdfMetadataResult()
    assert r.page_count == 0
    assert r.findings == []
    assert r.metadata == {}
    assert r.creation_equals_modification is True


def test_verification_report_collect_findings():
    report = VerificationReport()
    report.pdf_metadata = PdfMetadataResult(findings=[
        Finding("pdf_metadata", Severity.INFO, "A"),
    ])
    report.nlp = NlpVerificationResult(findings=[
        Finding("nlp", Severity.SUCCESS, "B"),
    ])
    collected = report.collect_findings()
    assert len(collected) == 2
    assert len(report.all_findings) == 2

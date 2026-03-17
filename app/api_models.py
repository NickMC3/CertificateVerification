"""Pydantic/JSON-serializable models for API responses."""
from typing import Any

from pydantic import BaseModel


class FindingOut(BaseModel):
    pillar: str
    severity: str
    message: str
    detail: str | None = None
    data: dict[str, Any] | None = None


class PdfMetadataOut(BaseModel):
    findings: list[FindingOut]
    metadata: dict[str, Any]
    page_count: int
    has_creation_date: bool
    has_modification_date: bool
    creation_equals_modification: bool
    producer: str | None
    creator: str | None


class NlpVerificationOut(BaseModel):
    findings: list[FindingOut]
    raw_text: str
    extracted: dict[str, Any]
    confidence: float


class ImageForensicsOut(BaseModel):
    findings: list[FindingOut]
    ela_score: float
    anomaly_regions: list[dict[str, Any]]
    skipped: bool
    skip_reason: str | None
    preview_image_b64: str | None = None


class CryptoVerificationOut(BaseModel):
    findings: list[FindingOut]
    is_signed: bool
    signature_valid: bool | None
    signer_info: dict[str, Any] | None


class VerificationReportOut(BaseModel):
    pdf_metadata: PdfMetadataOut | None = None
    nlp: NlpVerificationOut | None = None
    image_forensics: ImageForensicsOut | None = None
    crypto: CryptoVerificationOut | None = None
    all_findings: list[FindingOut] = []
    verdict: str = "review"
    confidence: float = 0.0
    preview_image_b64: str | None = None


def finding_to_out(f) -> FindingOut:
    from app.schemas import Finding
    return FindingOut(
        pillar=f.pillar,
        severity=f.severity.value if hasattr(f.severity, "value") else str(f.severity),
        message=f.message,
        detail=f.detail,
        data=f.data,
    )


def report_to_out(report) -> VerificationReportOut:
    from app.schemas import (
        VerificationReport,
        PdfMetadataResult,
        NlpVerificationResult,
        ImageForensicsResult,
        CryptoVerificationResult,
    )
    pdf_meta = None
    if report.pdf_metadata:
        r = report.pdf_metadata
        pdf_meta = PdfMetadataOut(
            findings=[finding_to_out(f) for f in r.findings],
            metadata=r.metadata,
            page_count=r.page_count,
            has_creation_date=r.has_creation_date,
            has_modification_date=r.has_modification_date,
            creation_equals_modification=r.creation_equals_modification,
            producer=r.producer,
            creator=r.creator,
        )
    nlp_out = None
    if report.nlp:
        r = report.nlp
        nlp_out = NlpVerificationOut(
            findings=[finding_to_out(f) for f in r.findings],
            raw_text=r.raw_text,
            extracted=r.extracted,
            confidence=r.confidence,
        )
    forensics_out = None
    if report.image_forensics:
        r = report.image_forensics
        forensics_out = ImageForensicsOut(
            findings=[finding_to_out(f) for f in r.findings],
            ela_score=r.ela_score,
            anomaly_regions=r.anomaly_regions,
            skipped=r.skipped,
            skip_reason=r.skip_reason,
            preview_image_b64=r.preview_image_b64,
        )
    crypto_out = None
    if report.crypto:
        r = report.crypto
        crypto_out = CryptoVerificationOut(
            findings=[finding_to_out(f) for f in r.findings],
            is_signed=r.is_signed,
            signature_valid=r.signature_valid,
            signer_info=r.signer_info,
        )
    return VerificationReportOut(
        pdf_metadata=pdf_meta,
        nlp=nlp_out,
        image_forensics=forensics_out,
        crypto=crypto_out,
        all_findings=[finding_to_out(f) for f in report.all_findings],
        verdict=report.verdict.value if hasattr(report.verdict, "value") else str(report.verdict),
        confidence=report.confidence,
        preview_image_b64=getattr(report, "preview_image_b64", None),
    )

"""Data models for verification report and pipeline results."""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Severity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    SUCCESS = "success"


@dataclass
class Finding:
    """Single finding from a verification step."""
    pillar: str  # pdf_metadata, nlp, image_forensics, crypto
    severity: Severity
    message: str
    detail: str | None = None
    data: dict[str, Any] | None = None


@dataclass
class PdfMetadataResult:
    """Results from PDF/metadata and structure analysis."""
    findings: list[Finding] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    page_count: int = 0
    has_creation_date: bool = False
    has_modification_date: bool = False
    creation_equals_modification: bool = True
    producer: str | None = None
    creator: str | None = None


@dataclass
class NlpVerificationResult:
    """Results from OCR and NLP content verification."""
    findings: list[Finding] = field(default_factory=list)
    raw_text: str = ""
    extracted: dict[str, Any] = field(default_factory=dict)  # name, degree, institution, date, etc.
    confidence: float = 0.0


@dataclass
class ImageForensicsResult:
    """Results from image forensic analysis."""
    findings: list[Finding] = field(default_factory=list)
    ela_score: float = 0.0  # 0-1 anomaly score
    anomaly_regions: list[dict[str, Any]] = field(default_factory=list)
    skipped: bool = False
    skip_reason: str | None = None
    # Optional base64-encoded PNG preview of the first page image.
    preview_image_b64: str | None = None


@dataclass
class CryptoVerificationResult:
    """Results from cryptographic/signature verification."""
    findings: list[Finding] = field(default_factory=list)
    is_signed: bool = False
    signature_valid: bool | None = None
    signer_info: dict[str, Any] | None = None


class Verdict(str, Enum):
    GENUINE = "genuine"
    REVIEW = "review"
    SUSPICIOUS = "suspicious"
    INVALID = "invalid"


@dataclass
class VerificationReport:
    """Full verification report combining all pillars."""
    pdf_metadata: PdfMetadataResult | None = None
    nlp: NlpVerificationResult | None = None
    image_forensics: ImageForensicsResult | None = None
    crypto: CryptoVerificationResult | None = None
    all_findings: list[Finding] = field(default_factory=list)
    verdict: Verdict = Verdict.REVIEW
    confidence: float = 0.0  # 0-100
    preview_image_b64: str | None = None

    def collect_findings(self) -> list[Finding]:
        """Gather all findings from each pillar into all_findings."""
        out: list[Finding] = []
        if self.pdf_metadata:
            out.extend(self.pdf_metadata.findings)
        if self.nlp:
            out.extend(self.nlp.findings)
        if self.image_forensics:
            out.extend(self.image_forensics.findings)
        if self.crypto:
            out.extend(self.crypto.findings)
        self.all_findings = out
        return out

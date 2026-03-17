"""PDF metadata and structural analysis for certificate verification."""
from pathlib import Path
from datetime import datetime

import fitz  # PyMuPDF
import pikepdf
import pdfplumber

from app.schemas import (
    Finding,
    PdfMetadataResult,
    Severity,
)


# Heuristic: known suspicious PDF producer strings that might indicate forgery tools
SUSPICIOUS_PRODUCERS = frozenset({
    "photoshop", "gimp", "inkscape", "libreoffice", "openoffice",
    "canva", "pdf editor", "pdf filler", "smallpdf", "ilovepdf",
})


def _parse_pdf_date(value: str | None) -> datetime | None:
    """Parse PDF date string (D:YYYYMMDDHHmmSS...) to datetime."""
    if not value or not value.strip():
        return None
    s = value.strip()
    if s.startswith("D:"):
        s = s[2:]
    # Take first 14 chars for YYYYMMDDHHmmSS
    s = s.replace("'", "")[:14]
    if len(s) < 8:
        return None
    try:
        y, m, d = int(s[:4]), int(s[4:6]), int(s[6:8])
        h = int(s[8:10]) if len(s) >= 10 else 0
        mi = int(s[10:12]) if len(s) >= 12 else 0
        sec = int(s[12:14]) if len(s) >= 14 else 0
        return datetime(y, m, d, h, mi, sec)
    except (ValueError, TypeError):
        return None


def analyze_pdf_metadata(pdf_path: str | Path) -> PdfMetadataResult:
    """
    Extract PDF metadata and run structural heuristics.
    Flags: missing dates, creation != modification, suspicious producer.
    """
    path = Path(pdf_path)
    if not path.exists():
        return PdfMetadataResult(
            findings=[Finding(
                pillar="pdf_metadata",
                severity=Severity.ERROR,
                message="PDF file not found",
                detail=str(path),
            )]
        )

    findings: list[Finding] = []
    metadata: dict[str, str] = {}
    page_count = 0
    has_creation = False
    has_modification = False
    creation_equals_modification = True
    producer: str | None = None
    creator: str | None = None

    try:
        with fitz.open(path) as doc:
            page_count = len(doc)
            meta = doc.metadata
            for k, v in meta.items():
                if v:
                    metadata[k] = str(v).strip()
            producer = meta.get("producer")
            creator = meta.get("creator")

            creation_raw = meta.get("creationDate")
            modification_raw = meta.get("modDate")
            creation_dt = _parse_pdf_date(creation_raw)
            modification_dt = _parse_pdf_date(modification_raw)
            has_creation = creation_dt is not None
            has_modification = modification_dt is not None

            if creation_dt and modification_dt:
                creation_equals_modification = (creation_dt == modification_dt)
                if not creation_equals_modification:
                    findings.append(Finding(
                        pillar="pdf_metadata",
                        severity=Severity.WARNING,
                        message="Creation and modification dates differ",
                        detail=f"Creation: {creation_raw}, Modification: {modification_raw}",
                        data={"creation": creation_raw, "modification": modification_raw},
                    ))
            if not has_creation:
                findings.append(Finding(
                    pillar="pdf_metadata",
                    severity=Severity.WARNING,
                    message="No creation date in PDF metadata",
                    detail="Document may have been stripped or edited.",
                ))
            if page_count == 0:
                findings.append(Finding(
                    pillar="pdf_metadata",
                    severity=Severity.ERROR,
                    message="PDF has no pages",
                ))
            elif page_count > 10:
                findings.append(Finding(
                    pillar="pdf_metadata",
                    severity=Severity.INFO,
                    message="PDF has many pages",
                    detail=f"Page count: {page_count}. Certificates are often 1–2 pages.",
                ))
    except Exception as e:
        findings.append(Finding(
            pillar="pdf_metadata",
            severity=Severity.ERROR,
            message="Failed to read PDF with PyMuPDF",
            detail=str(e),
        ))
        return PdfMetadataResult(
            findings=findings,
            metadata=metadata,
            page_count=page_count,
            has_creation_date=has_creation,
            has_modification_date=has_modification,
            creation_equals_modification=creation_equals_modification,
            producer=producer,
            creator=creator,
        )

    # Suspicious producer check
    if producer:
        lower = producer.lower()
        for suspicious in SUSPICIOUS_PRODUCERS:
            if suspicious in lower:
                findings.append(Finding(
                    pillar="pdf_metadata",
                    severity=Severity.WARNING,
                    message="PDF producer may indicate editing software",
                    detail=f"Producer: {producer}",
                    data={"producer": producer},
                ))
                break
    else:
        findings.append(Finding(
            pillar="pdf_metadata",
            severity=Severity.INFO,
            message="No producer field in PDF metadata",
        ))

    # Optional: pikepdf object count / structure sanity
    try:
        with pikepdf.open(path) as pdf:
            n_objects = len(pdf.objects)
            if n_objects > 5000:
                findings.append(Finding(
                    pillar="pdf_metadata",
                    severity=Severity.INFO,
                    message="PDF has unusually high object count",
                    detail=f"Objects: {n_objects}. May indicate complex or edited document.",
                    data={"object_count": n_objects},
                ))
    except Exception:
        pass  # Non-critical

    return PdfMetadataResult(
        findings=findings,
        metadata=metadata,
        page_count=page_count,
        has_creation_date=has_creation,
        has_modification_date=has_modification,
        creation_equals_modification=creation_equals_modification,
        producer=producer,
        creator=creator,
    )


def get_pdf_first_page_image(pdf_path: str | Path, dpi: int = 200) -> bytes | None:
    """Render first page of PDF to PNG bytes for OCR/forensics. Returns None on failure."""
    path = Path(pdf_path)
    if not path.exists():
        return None
    try:
        doc = fitz.open(path)
        if len(doc) == 0:
            doc.close()
            return None
        page = doc[0]
        mat = fitz.Matrix(dpi / 72, dpi / 72)
        pix = page.get_pixmap(matrix=mat, alpha=False)
        img_bytes = pix.tobytes("png")
        doc.close()
        return img_bytes
    except Exception:
        return None

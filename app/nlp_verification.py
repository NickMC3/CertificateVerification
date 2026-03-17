"""OCR and NLP-based content verification for degree certificates."""
import io
import logging
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import fitz
from PIL import Image

from app.schemas import Finding, NlpVerificationResult, Severity

logger = logging.getLogger(__name__)

_YEAR_TOKEN_RE = re.compile(r"\b([12][0-9O]{3})\b", re.IGNORECASE)


def _normalize_ocr_digits(s: str) -> str:
    """
    Normalize common OCR digit confusions.
    - Replace letter O with 0 inside numeric-looking tokens (e.g. 2O99 -> 2099).
    """
    return re.sub(r"(?<=\d)[oO](?=\d)", "0", s)


def _extract_years(text: str) -> list[int]:
    """Extract plausible 4-digit years from text, including common OCR variants."""
    if not text:
        return []
    years: list[int] = []
    normalized = _normalize_ocr_digits(text)
    for m in _YEAR_TOKEN_RE.finditer(normalized):
        token = m.group(1).upper().replace("O", "0")
        try:
            y = int(token)
        except ValueError:
            continue
        # Plausible bounds for credentials
        if 1900 <= y <= 2199:
            years.append(y)
    # Dedupe preserving order
    return list(dict.fromkeys(years))


def check_tesseract_available() -> bool:
    """Return True if `tesseract` is on PATH. Log a warning if not."""
    exe = shutil.which("tesseract")
    if exe:
        return True
    logger.warning(
        "Tesseract OCR is not available. Image-only or scanned PDFs will not have text extracted. "
        "Install Tesseract and add it to PATH (see README)."
    )
    return False


# Common degree patterns (regex)
DEGREE_PATTERNS = [
    r"\b(?:Bachelor|B\.?Sc\.?|B\.?A\.?|B\.?Eng\.?|B\.?Tech\.?)\b",
    r"\b(?:Master|M\.?Sc\.?|M\.?A\.?|M\.?Eng\.?|M\.?Tech\.?|M\.?Res\.?)\b",
    r"\b(?:Doctor|Ph\.?D\.?|D\.?Phil\.?|Ed\.?D\.?)\b",
    r"\b(?:Diploma|Certificate|Associate)\b",
    r"\b(?:Honours?|Honors?|Hons?)\b",
]

# Date patterns (year or full date)
DATE_PATTERNS = [
    r"\b(19|20)\d{2}\b",  # 19xx or 20xx
    r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},?\s+(19|20)\d{2}\b",
    r"\b\d{1,2}[/\-.]\d{1,2}[/\-.](19|20)\d{2}\b",
    r"\b(19|20)\d{2}[/\-.]\d{1,2}[/\-.]\d{1,2}\b",
]

# Institution-like phrases (heuristic)
INSTITUTION_PATTERNS = [
    r"\b(?:University|Universiteit|Universidad|Université)\s+of\s+[\w\s]+",
    r"\b(?:University|College|Institute|School)\s+[\w\s]+",
    r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\s+(?:University|College|Institute)\b",
]


def _extract_text_from_pdf(pdf_path: str | Path) -> str:
    """Extract text from PDF using PyMuPDF (no OCR)."""
    path = Path(pdf_path)
    if not path.exists():
        return ""
    try:
        doc = fitz.open(path)
        parts = []
        for page in doc:
            parts.append(page.get_text())
        doc.close()
        return "\n".join(parts).strip()
    except Exception:
        return ""


def _image_to_text(image_bytes: bytes) -> str:
    """Run Tesseract OCR on image bytes."""
    img = None
    try:
        img = Image.open(io.BytesIO(image_bytes))
        if img.mode != "RGB":
            img = img.convert("RGB")
    except Exception:
        return ""

    # Prefer pytesseract if it imports cleanly, but fall back to subprocess if the Python stack is broken.
    try:
        import pytesseract  # type: ignore
        return pytesseract.image_to_string(img).strip()
    except Exception as e:
        logger.warning("pytesseract unavailable; falling back to tesseract subprocess. Error: %s", e)

    tesseract_exe = shutil.which("tesseract")
    if not tesseract_exe:
        return ""

    try:
        with tempfile.TemporaryDirectory() as td:
            in_path = Path(td) / "page.png"
            out_base = Path(td) / "out"
            in_path.write_bytes(image_bytes)
            # Use a conservative config: OEM=3 (default), PSM=6 (block of text)
            cmd = [tesseract_exe, str(in_path), str(out_base), "--oem", "3", "--psm", "6"]
            subprocess.run(cmd, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            txt_path = Path(str(out_base) + ".txt")
            if txt_path.exists():
                return txt_path.read_text(encoding="utf-8", errors="ignore").strip()
    except Exception:
        return ""

    return ""


def _extract_with_regex(text: str, patterns: list[str]) -> list[str]:
    """Return list of first match per pattern (or all matches for multi)."""
    found: list[str] = []
    for pat in patterns:
        for m in re.finditer(pat, text, re.IGNORECASE):
            found.append(m.group(0).strip())
    return list(dict.fromkeys(found))  # preserve order, dedupe


def verify_content_nlp(
    pdf_path: str | Path,
    first_page_image_bytes: bytes | None = None,
    use_ocr_fallback: bool = True,
) -> NlpVerificationResult:
    """
    Extract text from PDF (and optionally OCR first page), then run rule-based
    extraction and validation for degree-like content.
    """
    path = Path(pdf_path)
    findings: list[Finding] = []
    raw_text = _extract_text_from_pdf(path)

    ocr_attempted = False
    if not raw_text.strip() and use_ocr_fallback and first_page_image_bytes:
        ocr_attempted = True
        raw_text = _image_to_text(first_page_image_bytes)
        if raw_text:
            findings.append(Finding(
                pillar="nlp",
                severity=Severity.INFO,
                message="Text obtained via OCR (PDF had no extractable text)",
            ))

    if not raw_text.strip():
        if ocr_attempted:
            findings.append(Finding(
                pillar="nlp",
                severity=Severity.ERROR,
                message="No text could be extracted; OCR returned no content",
                detail="The document may be image-only and Tesseract failed to read it (check that Tesseract is installed), or the file may be invalid or low quality. Certificates with no extractable text are often suspicious.",
            ))
        else:
            findings.append(Finding(
                pillar="nlp",
                severity=Severity.ERROR,
                message="No text could be extracted from the document",
                detail="PDF has no extractable text layer and no image was available for OCR. Document may be corrupted, empty, or invalid.",
            ))
        return NlpVerificationResult(
            findings=findings,
            raw_text=raw_text,
            extracted={},
            confidence=0.0,
        )

    extracted: dict[str, Any] = {
        "degrees": _extract_with_regex(raw_text, DEGREE_PATTERNS),
        "dates": _extract_with_regex(raw_text, DATE_PATTERNS),
        "institutions": _extract_with_regex(raw_text, INSTITUTION_PATTERNS),
        "years": _extract_years(raw_text),
    }

    # Heuristic confidence: have we found at least degree-like and date-like content?
    has_degree = len(extracted["degrees"]) > 0
    has_date = len(extracted["dates"]) > 0
    has_institution = len(extracted["institutions"]) > 0
    confidence = (0.4 if has_degree else 0) + (0.3 if has_date else 0) + (0.3 if has_institution else 0)

    if not has_degree:
        findings.append(Finding(
            pillar="nlp",
            severity=Severity.WARNING,
            message="No degree-type wording found in document",
            detail="Expected phrases like Bachelor, Master, PhD, Diploma, etc.",
        ))
    if not has_date:
        findings.append(Finding(
            pillar="nlp",
            severity=Severity.WARNING,
            message="No date or year found in document",
            detail="Certificates typically include a graduation or issue date.",
        ))
    if not has_institution:
        findings.append(Finding(
            pillar="nlp",
            severity=Severity.WARNING,
            message="No obvious institution name found",
            detail="Expected phrases like 'University of ...' or '... College'.",
        ))

    # Watermark/sample detection: many fake/example certificates include words like "example", "sample", "specimen".
    lower_text = raw_text.lower()
    for marker in ("example", "sample", "specimen"):
        if marker in lower_text:
            findings.append(Finding(
                pillar="nlp",
                severity=Severity.WARNING,
                message="Document text contains sample/example wording",
                detail="The word '%s' appears in the certificate text. This may indicate a template or example document rather than a real issued credential." % marker,
            ))
            break

    if has_degree and has_date:
        findings.append(Finding(
            pillar="nlp",
            severity=Severity.SUCCESS,
            message="Document contains degree-like and date content",
            data=extracted,
        ))

    # Future year check (pure NLP signal). Verdict logic will also apply a stronger penalty.
    years = extracted.get("years") or []
    if years:
        from datetime import datetime
        current_year = datetime.utcnow().year
        max_year = max(years)
        if max_year > current_year + 1:
            findings.append(Finding(
                pillar="nlp",
                severity=Severity.WARNING,
                message="Document contains a future year",
                detail=f"Found year {max_year}. Issued/graduation dates far in the future are unusual for real credentials.",
                data={"years": years, "max_year": max_year},
            ))

    return NlpVerificationResult(
        findings=findings,
        raw_text=raw_text[:5000],  # cap for report
        extracted=extracted,
        confidence=round(confidence, 2),
    )

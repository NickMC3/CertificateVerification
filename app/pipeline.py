"""Verification pipeline: run all pillars and produce a single report."""
from pathlib import Path
from datetime import datetime

from app.schemas import VerificationReport, Verdict, Severity, Finding
from app.pdf_analysis import analyze_pdf_metadata, get_pdf_first_page_image
from app.nlp_verification import verify_content_nlp
from app.image_forensics import run_image_forensics
from app.crypto_verification import verify_pdf_signatures


def _compute_verdict_and_confidence(report: VerificationReport) -> None:
    """Set report.verdict and report.confidence from findings and sub-scores."""
    confidence = 100.0
    has_critical = False
    risk_count = 0

    # No text at all is a strong fake/invalid signal
    if report.nlp and not report.nlp.raw_text.strip():
        confidence -= 50
        risk_count += 2
        has_critical = True
    elif report.nlp:
        # Content confidence 0-1 -> contribute up to 30 points
        confidence -= (1.0 - report.nlp.confidence) * 30
        if report.nlp.confidence < 0.5:
            risk_count += 1
        if not report.nlp.extracted.get("degrees"):
            confidence -= 15
            risk_count += 1
        if not report.nlp.extracted.get("dates"):
            confidence -= 10
            risk_count += 1
        if not report.nlp.extracted.get("institutions"):
            confidence -= 5

        # Future-dated certificates are highly suspicious
        years = report.nlp.extracted.get("years") or []
        if years:
            current_year = datetime.utcnow().year
            max_year = max(years)
            if max_year > current_year + 1:
                confidence -= 40
                risk_count += 3
                has_critical = True

        # Sample/example wording in the body text is a strong hint of a non-genuine certificate
        if report.nlp.raw_text:
            lower_text = report.nlp.raw_text.lower()
            if any(w in lower_text for w in ("example", "sample certificate", "specimen", "not valid")):
                confidence -= 25
                risk_count += 2

    # PDF metadata red flags
    if report.pdf_metadata:
        if not report.pdf_metadata.has_creation_date:
            confidence -= 12
            risk_count += 1
        if not report.pdf_metadata.creation_equals_modification:
            confidence -= 8
            risk_count += 1
        if report.pdf_metadata.producer:
            low = report.pdf_metadata.producer.lower()
            if any(x in low for x in ("photoshop", "gimp", "canva", "pdf editor", "ilovepdf", "smallpdf")):
                confidence -= 15
                risk_count += 1

    # Image forensics: high ELA suggests tampering
    if report.image_forensics and not report.image_forensics.skipped:
        if report.image_forensics.ela_score > 0.5:
            confidence -= 18
            risk_count += 1
        elif report.image_forensics.ela_score > 0.35:
            confidence -= 8

    # Count error/warning findings
    for f in report.all_findings:
        if f.severity == Severity.ERROR:
            confidence -= 12
            has_critical = True
        elif f.severity == Severity.WARNING:
            confidence -= 4

    confidence = max(0.0, min(100.0, confidence))

    if has_critical and confidence < 35:
        report.verdict = Verdict.INVALID
    elif confidence < 40 or risk_count >= 3:
        report.verdict = Verdict.SUSPICIOUS
    elif confidence < 70 or risk_count >= 1:
        report.verdict = Verdict.REVIEW
    else:
        report.verdict = Verdict.GENUINE

    report.confidence = round(confidence, 1)


def run_verification(
    pdf_path: str | Path,
    run_forensics: bool = True,
    run_crypto: bool = True,
) -> VerificationReport:
    """
    Run full verification pipeline on a PDF certificate.
    - PDF metadata and structure
    - OCR + NLP content verification (uses first-page render for OCR if needed)
    - Image forensics on first page (ELA, noise)
    - Cryptographic signature check
    """
    path = Path(pdf_path)
    report = VerificationReport()

    # 1. PDF metadata
    report.pdf_metadata = analyze_pdf_metadata(path)

    # 2. First-page image for OCR and forensics
    first_page_bytes = get_pdf_first_page_image(path)
    if first_page_bytes:
        import base64
        report.preview_image_b64 = "data:image/png;base64," + base64.b64encode(first_page_bytes).decode("ascii")
    if first_page_bytes is None and report.pdf_metadata is not None:
        report.pdf_metadata.findings.append(Finding(
            pillar="pdf_metadata",
            severity=Severity.WARNING,
            message="Unable to render first page preview",
            detail="First-page rendering failed. Preview, OCR fallback, and image forensics may be unavailable for this file.",
        ))

    # 3. NLP (OCR fallback if PDF has no text)
    report.nlp = verify_content_nlp(path, first_page_image_bytes=first_page_bytes, use_ocr_fallback=True)

    # 4. Image forensics (on first page)
    if run_forensics:
        report.image_forensics = run_image_forensics(image_bytes=first_page_bytes, pdf_path=path)
        # Attach a small preview image (as base64) for UI display, if available.
        # Even if forensics is skipped, a preview may still exist (e.g. if analysis failed later).
        if first_page_bytes and report.image_forensics:
            import base64
            report.image_forensics.preview_image_b64 = (
                "data:image/png;base64," + base64.b64encode(first_page_bytes).decode("ascii")
            )
    else:
        report.image_forensics = None

    # 5. Crypto
    if run_crypto:
        report.crypto = verify_pdf_signatures(path)
    else:
        report.crypto = None

    report.collect_findings()
    _compute_verdict_and_confidence(report)
    return report

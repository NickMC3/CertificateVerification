"""Cryptographic verification for signed PDFs."""
from pathlib import Path
from typing import Any

import pikepdf

from app.schemas import Finding, CryptoVerificationResult, Severity


def verify_pdf_signatures(pdf_path: str | Path) -> CryptoVerificationResult:
    """
    Check if PDF has embedded digital signatures and report validity.
    Uses pikepdf to detect signed PDFs; full signature crypto validation
    would require end-to-end PKCS#7 verification (pikepdf exposes some info).
    """
    path = Path(pdf_path)
    findings: list[Finding] = []

    if not path.exists():
        return CryptoVerificationResult(
            findings=[Finding(
                pillar="crypto",
                severity=Severity.ERROR,
                message="File not found",
                detail=str(path),
            )],
            is_signed=False,
        )

    is_signed = False
    signature_valid: bool | None = None
    signer_info: dict[str, Any] | None = None

    try:
        pdf = pikepdf.open(path)
        try:
            if hasattr(pdf, "open") and "/AcroForm" in pdf.Root:
                acro = pdf.Root.get("/AcroForm")
                if acro and "/SigFlags" in acro:
                    is_signed = True
            # Check for /Sig in catalog or in pages
            if "/AcroForm" in pdf.Root:
                acro = pdf.Root["/AcroForm"]
                if "/Fields" in acro:
                    for field in acro["/Fields"]:
                        if "/FT" in field and str(field["/FT"]) == "/Sig":
                            is_signed = True
                            break
            # Alternative: look for embedded signature dictionary
            for page in pdf.pages:
                if "/Annots" in page:
                    for annot in page["/Annots"]:
                        if "/Subtype" in annot and str(annot["/Subtype"]) == "/Widget":
                            if "/FT" in annot and str(annot.get("/FT")) == "/Sig":
                                is_signed = True
                                break
        finally:
            pdf.close()
    except Exception as e:
        findings.append(Finding(
            pillar="crypto",
            severity=Severity.ERROR,
            message="Failed to open PDF for signature check",
            detail=str(e),
        ))
        return CryptoVerificationResult(
            findings=findings,
            is_signed=False,
            signature_valid=None,
        )

    if not is_signed:
        findings.append(Finding(
            pillar="crypto",
            severity=Severity.INFO,
            message="Document is not digitally signed",
            detail="No embedded signature field or AcroForm signature found. Verification relies on other pillars.",
        ))
        return CryptoVerificationResult(
            findings=findings,
            is_signed=False,
            signature_valid=None,
            signer_info=signer_info,
        )

    # PDF is signed; full PKCS#7 verification would need cryptography + PDF byte range
    # For a free minimal implementation we report "signed" and note that full verification
    # requires the signer's certificate chain.
    findings.append(Finding(
        pillar="crypto",
        severity=Severity.SUCCESS,
        message="Document contains digital signature field(s)",
        detail="Full cryptographic verification of the signature value requires certificate chain and PKCS#7 validation.",
        data={"signer_info": signer_info},
    ))
    signer_info = {"status": "signed", "full_verification": "not_implemented"}

    return CryptoVerificationResult(
        findings=findings,
        is_signed=True,
        signature_valid=signature_valid,  # None = not verified
        signer_info=signer_info,
    )

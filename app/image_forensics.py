"""Image forensic analysis: ELA and classical tampering detection."""
from pathlib import Path
import io
from typing import Any

import cv2
import numpy as np
from PIL import Image

from app.schemas import Finding, ImageForensicsResult, Severity


def _bytes_to_bgr(image_bytes: bytes) -> np.ndarray | None:
    """Decode image bytes to BGR numpy array for OpenCV."""
    try:
        nparr = np.frombuffer(image_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img is None:
            pil_img = Image.open(io.BytesIO(image_bytes))
            img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
        return img
    except Exception:
        return None


def error_level_analysis(image_bytes: bytes, quality: int = 90) -> tuple[float, list[dict[str, Any]]]:
    """
    Error Level Analysis: re-encode at fixed quality and compare.
    Tampered regions often show different compression artifacts.
    Returns (anomaly_score 0-1, list of region descriptors).
    """
    img = _bytes_to_bgr(image_bytes)
    if img is None or img.size == 0:
        return 0.0, []

    # Encode and decode at fixed quality to get "expected" compression
    enc_params = [cv2.IMWRITE_JPEG_QUALITY, quality]
    _, enc = cv2.imencode(".jpg", img, enc_params)
    decoded = cv2.imdecode(enc, cv2.IMREAD_COLOR)
    if decoded is None:
        return 0.0, []

    # Absolute difference
    diff = cv2.absdiff(img, decoded)
    gray_diff = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)
    _, diff_binary = cv2.threshold(gray_diff, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    # Anomaly score: fraction of pixels with high error level (normalized)
    h, w = gray_diff.shape[:2]
    mean_err = float(np.mean(gray_diff))
    std_err = float(np.std(gray_diff))
    high_err_ratio = float(np.sum(gray_diff > (mean_err + 2 * std_err)) / (h * w)) if (h * w) > 0 else 0

    # Score 0-1: higher = more anomalous (more pixels with high error)
    anomaly_score = min(1.0, high_err_ratio * 5)  # scale

    # Optional: find connected regions of high difference
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(diff_binary, connectivity=8)
    regions: list[dict[str, Any]] = []
    for i in range(1, num_labels):
        area = stats[i, cv2.CC_STAT_AREA]
        if area > 100:  # min region size
            x, y, ww, hh = stats[i, cv2.CC_STAT_LEFT], stats[i, cv2.CC_STAT_TOP], stats[i, cv2.CC_STAT_WIDTH], stats[i, cv2.CC_STAT_HEIGHT]
            regions.append({"x": int(x), "y": int(y), "width": int(ww), "height": int(hh), "area": int(area)})

    return anomaly_score, regions[:20]  # cap regions


def noise_variance_analysis(image_bytes: bytes) -> float:
    """
    Inconsistent noise variance can indicate splicing (different sources).
    Returns a simple inconsistency score 0-1 (higher = more inconsistent).
    """
    img = _bytes_to_bgr(image_bytes)
    if img is None or img.size == 0:
        return 0.0
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    # Split into blocks and compute variance per block
    h, w = gray.shape[:2]
    bh, bw = max(16, h // 8), max(16, w // 8)
    variances: list[float] = []
    for y in range(0, h - bh, bh):
        for x in range(0, w - bw, bw):
            block = gray[y : y + bh, x : x + bw]
            v = float(np.var(block))
            variances.append(v)
    if len(variances) < 4:
        return 0.0
    std_of_var = float(np.std(variances))
    mean_var = float(np.mean(variances))
    if mean_var < 1e-6:
        return 0.0
    # Coefficient of variation of block variances
    cv_score = std_of_var / mean_var
    return min(1.0, cv_score / 2.0)


def run_image_forensics(image_bytes: bytes | None, pdf_path: str | Path | None = None) -> ImageForensicsResult:
    """
    Run ELA and noise variance analysis. If image_bytes is None and pdf_path
    is provided, render first page of PDF to image and analyse.
    """
    from app.pdf_analysis import get_pdf_first_page_image

    findings: list[Finding] = []
    if image_bytes is None and pdf_path:
        image_bytes = get_pdf_first_page_image(pdf_path)
    if not image_bytes:
        return ImageForensicsResult(
            findings=[Finding(
                pillar="image_forensics",
                severity=Severity.WARNING,
                message="No image available for forensics",
                detail="Provide PDF or image file.",
            )],
            skipped=True,
            skip_reason="No image data",
        )

    ela_score, ela_regions = error_level_analysis(image_bytes)
    noise_score = noise_variance_analysis(image_bytes)

    # Combine into single anomaly score (weighted)
    combined_score = 0.6 * ela_score + 0.4 * noise_score

    if combined_score > 0.6:
        findings.append(Finding(
            pillar="image_forensics",
            severity=Severity.WARNING,
            message="Possible image tampering or inconsistent compression",
            detail=f"ELA anomaly score: {ela_score:.2f}, noise variance score: {noise_score:.2f}.",
            data={"ela_score": ela_score, "noise_score": noise_score, "regions": ela_regions},
        ))
    elif combined_score > 0.35:
        findings.append(Finding(
            pillar="image_forensics",
            severity=Severity.INFO,
            message="Minor compression or noise inconsistencies detected",
            detail="May be normal for scanned documents.",
            data={"ela_score": ela_score, "noise_score": noise_score},
        ))
    else:
        findings.append(Finding(
            pillar="image_forensics",
            severity=Severity.SUCCESS,
            message="No significant tampering indicators from ELA or noise analysis",
            data={"ela_score": ela_score, "noise_score": noise_score},
        ))

    return ImageForensicsResult(
        findings=findings,
        ela_score=round(ela_score, 3),
        anomaly_regions=ela_regions,
        skipped=False,
    )

"""Tests for image forensic analysis."""
import pytest
import cv2
import numpy as np

from app.image_forensics import run_image_forensics, error_level_analysis, _bytes_to_bgr


def test_bytes_to_bgr_valid_png():
    # Minimal 2x2 PNG (binary from a real tiny PNG)
    from PIL import Image
    import io
    img = np.zeros((10, 10, 3), dtype=np.uint8)
    img[:] = (100, 150, 200)
    pil = Image.fromarray(img)
    buf = io.BytesIO()
    pil.save(buf, format="PNG")
    bgr = _bytes_to_bgr(buf.getvalue())
    assert bgr is not None
    assert bgr.shape[0] == 10 and bgr.shape[1] == 10


def test_error_level_analysis_returns_scores():
    # Create minimal image as PNG bytes
    img = np.ones((50, 50, 3), dtype=np.uint8) * 128
    _, enc = cv2.imencode(".png", img)
    img_bytes = enc.tobytes()
    score, regions = error_level_analysis(img_bytes)
    assert isinstance(score, float)
    assert 0 <= score <= 1.0
    assert isinstance(regions, list)


def test_run_image_forensics_with_bytes():
    img = np.ones((80, 80, 3), dtype=np.uint8) * 200
    _, enc = cv2.imencode(".png", img)
    result = run_image_forensics(image_bytes=enc.tobytes(), pdf_path=None)
    assert result.skipped is False
    assert result.ela_score >= 0
    assert len(result.findings) >= 1


def test_run_image_forensics_with_pdf(sample_pdf_path):
    result = run_image_forensics(image_bytes=None, pdf_path=sample_pdf_path)
    assert result.skipped is False
    assert result.ela_score >= 0
    assert isinstance(result.findings, list)


def test_run_image_forensics_no_input():
    result = run_image_forensics(image_bytes=None, pdf_path=None)
    assert result.skipped is True
    assert result.skip_reason
    assert any(f.severity.value == "warning" for f in result.findings)

"""Tests for FastAPI endpoints."""
import io
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_root_returns_html(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers.get("content-type", "")
    assert "Degree" in r.text or "Verify" in r.text


def test_verify_requires_pdf(client, sample_pdf_path):
    # Send non-PDF
    r = client.post("/verify", files={"file": ("x.txt", io.BytesIO(b"not a pdf"), "text/plain")})
    assert r.status_code == 400


def test_verify_accepts_pdf(client, sample_pdf_path):
    with open(sample_pdf_path, "rb") as f:
        r = client.post("/verify", files={"file": ("cert.pdf", f, "application/pdf")})
    assert r.status_code == 200
    data = r.json()
    assert "pdf_metadata" in data
    assert "nlp" in data
    assert "image_forensics" in data
    assert "crypto" in data
    assert "all_findings" in data
    assert data["pdf_metadata"]["page_count"] == 1
    assert isinstance(data["all_findings"], list)
    assert "verdict" in data
    assert "confidence" in data
    assert data["verdict"] in ("genuine", "review", "suspicious", "invalid")
    assert isinstance(data["confidence"], (int, float))

"""FastAPI application for degree certificate verification."""
import logging
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.pipeline import run_verification
from app.api_models import report_to_out, VerificationReportOut
from app.nlp_verification import check_tesseract_available

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Degree Verification Tool",
    description="AI-assisted verification of student degree certificates (PDF metadata, NLP, image forensics, crypto).",
    version="1.2.0",
)

# Mount static files (front-end) if directory exists
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.on_event("startup")
def _check_tesseract_on_startup() -> None:
    logger.info("Running app from %s", Path(__file__).resolve())
    try:
        # Pydantic v2
        fields = getattr(VerificationReportOut, "model_fields", {})
        logger.info("API schema fields: %s", ", ".join(sorted(fields.keys())) if fields else "(unknown)")
    except Exception:
        pass
    check_tesseract_available()


@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the upload UI."""
    index = STATIC_DIR / "index.html"
    if index.exists():
        return index.read_text(encoding="utf-8")
    return """
    <!DOCTYPE html>
    <html>
    <head><title>Degree Verification</title></head>
    <body>
    <h1>Degree Verification Tool</h1>
    <p>Upload a PDF certificate to verify.</p>
    <form action="/verify" method="post" enctype="multipart/form-data">
      <input type="file" name="file" accept=".pdf" required />
      <button type="submit">Verify</button>
    </form>
    <p><a href="/docs">API docs</a></p>
    </body>
    </html>
    """


@app.post("/verify", response_model=VerificationReportOut)
async def verify_certificate(file: UploadFile = File(...)):
    """Upload a PDF certificate and run full verification pipeline."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a PDF file.")

    try:
        contents = await file.read()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read file: {e}")

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(contents)
        tmp_path = Path(tmp.name)

    try:
        report = run_verification(tmp_path, run_forensics=True, run_crypto=True)
        return report_to_out(report)
    finally:
        tmp_path.unlink(missing_ok=True)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/debug")
async def debug():
    """
    Debug endpoint to confirm which code the server is running.
    Useful when the browser/UI doesn't match expected API response fields.
    """
    fields = getattr(VerificationReportOut, "model_fields", None)
    field_names = sorted(list(fields.keys())) if isinstance(fields, dict) else []
    return {
        "app_version": app.version,
        "main_py": str(Path(__file__).resolve()),
        "static_dir": str(STATIC_DIR.resolve()),
        "verification_report_out_fields": field_names,
        "has_preview_image_b64": "preview_image_b64" in field_names,
        "has_image_forensics_preview": "image_forensics" in field_names,
    }

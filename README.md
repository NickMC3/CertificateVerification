# Degree Verification Tool

AI-assisted verification of student degree certificates using:

- **PDF metadata and structural analysis** – creation/modification dates, producer, object count
- **NLP content verification** – OCR (Tesseract) and rule-based extraction of degree type, dates, institution
- **Image forensics** – Error Level Analysis (ELA) and noise variance for tampering detection
- **Cryptographic verification** – detection of embedded PDF digital signatures

All components use free, open-source libraries (no paid APIs).

**Quick start (after setup):** run tests with `python -m pytest tests/ -v`; run the app with `uvicorn app.main:app --reload --host localhost --port 8000` then open http://localhost:8000.

## Requirements

- Python 3.10+
- [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) installed on the system (for OCR fallback when PDF has no extractable text)

## Setup

1. Create a virtual environment (recommended) and activate it:

   ```bash
   cd CertificateVerification
   python -m venv venv
   # Windows (PowerShell):
   .\venv\Scripts\Activate.ps1
   # Windows (cmd):
   venv\Scripts\activate.bat
   # macOS/Linux:
   source venv/bin/activate
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Download spaCy language model (for optional NLP improvements):

   ```bash
   python -m spacy download en_core_web_sm
   ```

4. Ensure Tesseract is installed and on your PATH, or set `TESSDATA_PREFIX` / configure `pytesseract.pytesseract.tesseract_cmd` in code if needed.

---

## How to run the project

From the project root (`CertificateVerification/`), with your virtual environment activated and dependencies installed:

```bash
uvicorn app.main:app --reload --host localhost --port 8000
```

- **Web UI:** open **http://localhost:8000** in a browser to upload a PDF and view the verification report.
- **API docs:** **http://localhost:8000/docs**
- **Health check:** **http://localhost:8000/health**

To use a different port, change `8000` in the command (e.g. `--port 8080`).

---

## How to run tests

With dependencies installed (and the same virtual environment activated), run the full test suite:

```bash
python -m pytest tests/ -v
```

- Runs 25 tests: schemas, PDF metadata, NLP verification, image forensics, crypto verification, pipeline, and FastAPI endpoints.
- Optional: `python -m pytest tests/ -v --tb=long` for fuller tracebacks on failure.
- Optional: `python -m pytest tests/test_api.py -v` to run only API tests.

The test client requires `httpx`; it is listed in `requirements.txt`.

## Usage

1. **Web UI**: Open the app, choose a PDF certificate, click **Verify**. The report shows findings from each pillar (metadata, NLP, image forensics, crypto) and extracted content.
2. **API**: `POST /verify` with `multipart/form-data` and field `file` (PDF). Response is a JSON verification report.

## Project structure

```
CertificateVerification/
├── app/
│   ├── __init__.py
│   ├── schemas.py          # Data models (Finding, Report, etc.)
│   ├── pdf_analysis.py     # PDF metadata and structure
│   ├── nlp_verification.py # OCR + content extraction/validation
│   ├── image_forensics.py  # ELA and noise analysis
│   ├── crypto_verification.py # Signature detection
│   ├── pipeline.py         # Runs all pillars
│   ├── api_models.py       # Pydantic models for API
│   └── main.py             # FastAPI app
├── static/
│   └── index.html          # Upload and results UI
├── requirements.txt
└── README.md
```

## Optional: run without Tesseract

If Tesseract is not installed, the tool still works: PDF text is extracted with PyMuPDF. OCR is only used when the PDF has no extractable text (e.g. image-only scans). In that case you will see a warning and no extracted content unless you install Tesseract.

## License

Use as needed for your project. Dependencies have their own licenses (e.g. Apache 2.0, MIT).

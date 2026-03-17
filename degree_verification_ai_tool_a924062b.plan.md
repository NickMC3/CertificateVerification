---
name: Degree verification AI tool
overview: A plan for building a free, open-source degree verification tool that combines image forensics, NLP content verification, PDF/metadata analysis, and optional cryptographic validation—with realistic difficulty and scope.
todos: []
isProject: false
---

# Degree Verification Tool Using AI Techniques (Free Stack)

## Feasibility summary


| Pillar                             | Difficulty  | Free? | Notes                                                   |
| ---------------------------------- | ----------- | ----- | ------------------------------------------------------- |
| **PDF & metadata analysis**        | Easy        | Yes   | Mature Python libraries, no APIs                        |
| **NLP for content verification**   | Easy–Medium | Yes   | Tesseract + spaCy/regex; no paid APIs                   |
| **Image forensics**                | Medium–Hard | Yes*  | Local models possible; GPU helps for deep learning      |
| **Blockchain / crypto validation** | Medium      | Yes   | Only if issuers already sign credentials; standard libs |


 “Free” = open-source stack; heavy image-forensics models may need local GPU for speed.

---

## 1. PDF and metadata structural analysis (easiest)

**Goal:** Detect anomalies in PDF structure and metadata (creation tool, dates, fonts, object stream).

**Free stack:**

- **PyMuPDF** or **pikepdf** – extract metadata (creator, producer, dates), page count, embedded fonts.
- **pdfplumber** – tables and text structure.
- **Custom heuristics** – e.g. “modified date ≠ creation date”, suspicious producer strings, unexpected object counts.

**Difficulty:** Low. Straightforward scripting; no ML required for a first version.

---

## 2. NLP for content verification

**Goal:** Extract and check text (name, degree, institution, date, etc.) and flag inconsistencies or implausible content.

**Free stack:**

- **Tesseract OCR** – extract text from PDF pages or images (free, offline).
- **spaCy** (small models) or **regex + rules** – parse dates, names, degree names, institution names.
- **Optional:** Local sentence-transformers or a small local LLM for semantic checks (e.g. “does this paragraph describe a real degree type?”) – fully offline.

**Difficulty:** Easy for rule-based extraction + validation; medium if you add semantic checks with local models.

---

## 3. Image forensic techniques with AI

**Goal:** Detect tampering (splicing, copy-move, resampling, compression inconsistencies) on certificate images or rendered PDF pages.

**Free stack:**

- **Classical:** Error Level Analysis (ELA), noise variance maps, basic clone detection (e.g. block matching) – **OpenCV**, **scikit-image**.
- **Learning-based:** Use open-source forensics models (e.g. from papers/code on manipulation detection, GAN-generated image detection). Run with **PyTorch** or **TensorFlow** on CPU; GPU optional but recommended for larger models.

**Difficulty:** Medium–high. Integrating and tuning pretrained forensics models is the main effort; running them “for free” is feasible with local hardware.

---

## 4. Blockchain and cryptographic credential validation

**Goal:** Verify credentials that are already signed (e.g. Verifiable Credentials, signed PDFs, or on-chain attestations).

**Free stack:**

- **Cryptography (Python)** – verify PKCS#7/PDF signatures, check certificates.
- **Verifiable Credentials (e.g. W3C)** – use existing libraries (e.g. **vc-py**, *did-sdk- style libs**) to verify proofs and issuer keys.
- **Blockchain** – only if your ecosystem uses it; then use public RPC + free tier or local node for reads.

**Difficulty:** Medium. Straightforward if you only validate existing signed formats; harder if you must define issuance flows and chains yourself.

---

## Suggested architecture (high level)

```mermaid
flowchart LR
  subgraph input [Input]
    PDF[PDF upload]
    Img[Image export]
  end
  
  subgraph pipeline [Verification pipeline]
    META[Metadata and PDF structure]
    OCR[OCR and NLP]
    FORENSIC[Image forensics]
    CRYPTO[Crypto or blockchain]
  end
  
  subgraph output [Output]
    REPORT[Verification report]
  end
  
  PDF --> META
  PDF --> OCR
  PDF --> Img
  Img --> FORENSIC
  PDF --> CRYPTO
  META --> REPORT
  OCR --> REPORT
  FORENSIC --> REPORT
  CRYPTO --> REPORT
```



- **Input:** User uploads a degree certificate (PDF and/or image).
- **Pipeline:** Run in parallel or sequence: metadata/PDF analysis, OCR + NLP checks, image forensics (on rendered page or separate image), and—if applicable—crypto/blockchain validation.
- **Output:** Single report with scores/flags and short explanations (e.g. “metadata consistent”, “date format invalid”, “possible tampering in region X”, “signature valid”).

---

## Recommended tech stack (all free/open-source)

- **Language:** Python 3.10+.
- **PDF:** PyMuPDF, pikepdf, pdfplumber.
- **OCR:** Tesseract (pytesseract).
- **NLP:** spaCy (small model), regex; optional: transformers + small local model.
- **Image forensics:** OpenCV, scikit-image; optional: PyTorch + a published forensics model.
- **Crypto:** `cryptography`, `PyPDF2` or pikepdf for signature validation; optional: VC/DID libs.
- **API:** FastAPI or Flask for a simple REST or upload endpoint.
- **Front-end (optional):** Simple HTML/JS upload + results page, or a minimal React/Vue app.

No paid APIs or proprietary services are required for the above.

---

## Scope and phasing

- **Phase 1 (MVP):** PDF metadata + structure analysis + OCR + rule-based NLP checks. Delivers clear value with low complexity.
- **Phase 2:** Add image forensics (ELA + one pretrained model) on rendered first page or uploaded image.
- **Phase 3:** Add cryptographic verification for signed PDFs or Verifiable Credentials if your use case has them.
- **Phase 4 (optional):** Blockchain checks only if your institutions actually issue on-chain.

---

## Conclusion

Building a **free** degree-checking tool that uses your four research areas is **feasible**:

- **Easiest:** PDF/metadata and NLP content verification (fully free, moderate effort).
- **Harder but doable:** Image forensics with open-source AI (free, more effort; GPU optional).
- **Depends on ecosystem:** Blockchain/crypto validation (free in terms of software; only useful if issuers already sign or use chains).

I can next outline concrete file structure, module boundaries, and example libraries/commands for Phase 1 in your `CertificateVerification` repo, or focus on one pillar (e.g. PDF + NLP only) for a minimal first deliverable.
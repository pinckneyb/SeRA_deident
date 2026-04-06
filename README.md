# PDF De-identification Starter App

This project provides a practical baseline for:

1. Ingesting PDFs.
2. De-identifying them with true PDF redaction.
3. Extracting data only from the de-identified output.

It is designed to avoid reinventing core components by combining mature libraries:

- `PyMuPDF` for PDF coordinate handling and irreversible redaction application.
- `Microsoft Presidio` for PII detection.
- `OCRmyPDF` (optional) for scanned PDFs.
- `FastAPI` for service endpoints.

## Why this stack

- Strong open-source maturity and recent maintenance.
- Self-hosted privacy-first architecture.
- Clear upgrade path to managed cloud services if needed.

## Architecture

Flow:

1. Accept input PDF bytes.
2. If scanned/no text, run OCR (`OCRmyPDF`) if enabled.
3. Extract per-page text plus word bounding boxes.
4. Detect PII spans using Presidio.
5. Map spans to boxes and apply PDF redactions.
6. Extract text/key-value style fields from the redacted PDF.
7. Return:
   - Redacted PDF
   - De-identified extracted data
   - Redaction report

## Quick start

### 1) Create environment and install

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .
```

### 2) Optional NLP model for stronger Presidio detection

```powershell
python -m spacy download en_core_web_sm
```

If missing, the app falls back to regex recognizers.

### 3) Optional OCR dependency

Install `ocrmypdf` and its system dependencies (Tesseract + Ghostscript).

### 4) Run API

```powershell
uvicorn pdf_deid.api:app --reload --host 0.0.0.0 --port 8000
```

### 5) Run CLI

```powershell
python -m pdf_deid.cli input.pdf --output-dir .\out
```

## API usage

`POST /process` (multipart/form-data):

- `file`: PDF file
- `language`: default `en`
- `score_threshold`: default `0.45`
- `force_ocr`: default `false`
- `ocr_language`: default `eng`
- `include_pdf_base64`: default `false`

Response includes:

- `summary`
- `detections`
- `extracted`
- optionally `redacted_pdf_base64`

## CLI output

For input `input.pdf`, outputs under target directory:

- `input.redacted.pdf`
- `input.extracted.json`
- `input.report.json`

## Important safety notes

- Automated detection is probabilistic and can miss entities.
- Always include a human QA step for sensitive or regulated workflows.
- Add a redaction validation gate (for example, `x-ray`) before release.

## Next production steps

1. Add persistent object storage + async jobs (queue/worker).
2. Add manual review UI for proposed redactions.
3. Add policy presets (HIPAA/GDPR/PCI) and dataset-specific recognizers.
4. Add end-to-end regression test corpus of real PDFs.

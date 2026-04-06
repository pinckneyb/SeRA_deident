# Build-vs-Buy Research Snapshot (2026-04-06)

This list captures repositories and solutions worth reusing before building from scratch.

## Open-source repos

1. [microsoft/presidio](https://github.com/microsoft/presidio)
- Stars: ~7.5k
- License: MIT
- Fit: PII detection/anonymization core for text and image contexts.

2. [Unstructured-IO/unstructured](https://github.com/Unstructured-IO/unstructured)
- Stars: ~14k
- License: Apache-2.0
- Fit: robust PDF/document ingestion and extraction layer.

3. [opendatalab/MinerU](https://github.com/opendatalab/MinerU)
- Stars: ~58k
- License: AGPL-3.0
- Fit: strong complex-doc extraction; licensing may be restrictive for some commercial usage.

4. [seanpedrick-case/doc_redaction](https://github.com/seanpedrick-case/doc_redaction)
- Stars: ~46
- License: no explicit OSS license currently shown
- Fit: useful reference implementation for OCR+redaction UX; legal caution for production reuse.

5. [sam247/openredaction](https://github.com/sam247/openredaction)
- Stars: ~75
- License: MIT
- Fit: regex-first PII detection library for JS/TS text pipelines.

6. [freelawproject/x-ray](https://github.com/freelawproject/x-ray)
- Stars: ~796
- License: BSD-2-Clause
- Fit: QA tool to detect bad/incomplete PDF redactions.

7. [GoogleCloudPlatform/dlp-pdf-redaction](https://github.com/GoogleCloudPlatform/dlp-pdf-redaction)
- Stars: ~63
- License: Apache-2.0
- Fit: serverless reference pattern for DLP-backed PDF redaction.

8. [itext/itext-pdfsweep-java](https://github.com/itext/itext-pdfsweep-java) / [dotnet](https://github.com/itext/itext-pdfsweep-dotnet)
- Fit: commercial/AGPL SDK option for irreversible PDF redaction.

## Managed cloud options

1. AWS:
- Textract docs: https://docs.aws.amazon.com/textract/latest/dg/what-is.html
- Comprehend PII docs: https://docs.aws.amazon.com/comprehend/latest/dg/how-pii.html

2. Google Cloud:
- Sensitive Data Protection de-identification: https://cloud.google.com/sensitive-data-protection/docs/deidentify-sensitive-data
- Document AI overview: https://cloud.google.com/document-ai/docs/overview

3. Azure:
- Azure AI Language PII: https://learn.microsoft.com/en-us/azure/ai-services/language-service/personally-identifiable-information/overview
- Azure Document Intelligence: https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/overview

## Recommendation

For a self-hosted MVP:

- Ingestion/extraction: `PyMuPDF` (and optionally `Unstructured`)
- PII detection: `Presidio`
- Redaction application: `PyMuPDF` redaction annotations + apply
- OCR fallback: `OCRmyPDF`
- Quality gate: `x-ray`

This repo scaffold implements that approach.

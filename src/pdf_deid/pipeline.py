from __future__ import annotations

from dataclasses import asdict, dataclass

import fitz

from .extractor import extract_from_redacted_pdf
from .ocr import ensure_searchable_pdf
from .pdf_text import extract_page_text_with_tokens
from .pii_engine import PIIDetector
from .redactor import apply_redactions
from .types import PIISpan


@dataclass(slots=True)
class ProcessOptions:
    language: str = "en"
    score_threshold: float = 0.45
    force_ocr: bool = False
    ocr_language: str = "eng"


@dataclass(slots=True)
class ProcessResult:
    redacted_pdf_bytes: bytes
    summary: dict
    detections: list[dict]
    extracted: dict

    def to_dict(self, include_pdf_base64: bool = False) -> dict:
        data = {
            "summary": self.summary,
            "detections": self.detections,
            "extracted": self.extracted,
        }
        if include_pdf_base64:
            import base64

            data["redacted_pdf_base64"] = base64.b64encode(self.redacted_pdf_bytes).decode("ascii")
        return data


class DeidentifyPipeline:
    def __init__(self) -> None:
        self.detector = PIIDetector()

    def process_pdf(self, pdf_bytes: bytes, options: ProcessOptions | None = None) -> ProcessResult:
        opts = options or ProcessOptions()
        searchable_pdf = ensure_searchable_pdf(
            pdf_bytes,
            force_ocr=opts.force_ocr,
            ocr_language=opts.ocr_language,
        )

        doc = fitz.open(stream=searchable_pdf, filetype="pdf")
        try:
            pages = extract_page_text_with_tokens(doc)
        finally:
            doc.close()

        spans: list[PIISpan] = []
        detections: list[dict] = []
        for page in pages:
            findings = self.detector.detect(
                page.text,
                language=opts.language,
                score_threshold=opts.score_threshold,
            )
            for finding in findings:
                span = PIISpan(
                    page_number=page.page_number,
                    start=finding.start,
                    end=finding.end,
                    entity_type=finding.entity_type,
                    score=finding.score,
                )
                spans.append(span)
                detections.append(asdict(span))

        redacted_pdf, summary = apply_redactions(searchable_pdf, pages, spans)
        extracted = extract_from_redacted_pdf(redacted_pdf)

        final_summary = summary.to_dict()
        final_summary["detections"] = len(spans)
        final_summary["input_pages"] = len(pages)

        return ProcessResult(
            redacted_pdf_bytes=redacted_pdf,
            summary=final_summary,
            detections=detections,
            extracted=extracted,
        )

from __future__ import annotations

from dataclasses import asdict, dataclass

import fitz

from .extractor import extract_from_redacted_pdf
from .llm_second_pass import LLMSecondPassDetector, LLMSecondPassOptions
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
    use_llm_second_pass: bool = False
    llm_endpoint: str = "http://127.0.0.1:1234/v1/chat/completions"
    llm_model: str | None = None
    llm_api_key: str | None = None
    llm_timeout_sec: int = 45
    llm_confidence_threshold: float = 0.6
    llm_max_chars: int = 12000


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
        presidio_count = 0
        llm_count = 0

        llm_detector = LLMSecondPassDetector(
            LLMSecondPassOptions(
                enabled=opts.use_llm_second_pass,
                endpoint=opts.llm_endpoint,
                model=opts.llm_model,
                api_key=opts.llm_api_key,
                timeout_sec=opts.llm_timeout_sec,
                confidence_threshold=opts.llm_confidence_threshold,
                max_chars=opts.llm_max_chars,
            )
        )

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
                    source="presidio",
                )
                spans.append(span)
                detections.append(asdict(span))
                presidio_count += 1

            if opts.use_llm_second_pass:
                llm_findings = llm_detector.detect(page.text, language=opts.language)
                for finding in llm_findings:
                    span = PIISpan(
                        page_number=page.page_number,
                        start=finding.start,
                        end=finding.end,
                        entity_type=finding.entity_type,
                        score=finding.score,
                        source="llm_second_pass",
                    )
                    spans.append(span)
                    llm_count += 1

        spans = _dedupe_spans_keep_highest_score(spans)
        detections = [asdict(span) for span in spans]

        redacted_pdf, summary = apply_redactions(searchable_pdf, pages, spans)
        extracted = extract_from_redacted_pdf(redacted_pdf)

        final_summary = summary.to_dict()
        final_summary["detections"] = len(spans)
        final_summary["input_pages"] = len(pages)
        final_summary["presidio_detections"] = presidio_count
        final_summary["llm_second_pass_detections"] = llm_count
        final_summary["llm_second_pass_enabled"] = opts.use_llm_second_pass

        return ProcessResult(
            redacted_pdf_bytes=redacted_pdf,
            summary=final_summary,
            detections=detections,
            extracted=extracted,
        )


def _dedupe_spans_keep_highest_score(spans: list[PIISpan]) -> list[PIISpan]:
    best: dict[tuple[int, int, int, str], PIISpan] = {}
    for span in spans:
        key = (span.page_number, span.start, span.end, span.entity_type)
        existing = best.get(key)
        if existing is None or span.score > existing.score:
            best[key] = span
    return sorted(best.values(), key=lambda s: (s.page_number, s.start, s.end, s.entity_type))

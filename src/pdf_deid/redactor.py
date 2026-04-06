from __future__ import annotations

from collections import defaultdict

import fitz

from .span_utils import boxes_for_span
from .types import PIISpan, PageText, RedactionSummary


def apply_redactions(
    pdf_bytes: bytes,
    page_text: list[PageText],
    spans: list[PIISpan],
    fill_color: tuple[float, float, float] = (0, 0, 0),
) -> tuple[bytes, RedactionSummary]:
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    spans_by_page: dict[int, list[PIISpan]] = defaultdict(list)
    for span in spans:
        spans_by_page[span.page_number].append(span)

    redaction_boxes = 0
    pages_with_redactions = 0

    try:
        for page_info in page_text:
            page = doc[page_info.page_number]
            page_spans = spans_by_page.get(page_info.page_number, [])
            if not page_spans:
                continue

            page_redactions = 0
            for span in page_spans:
                boxes = boxes_for_span(page_info.tokens, span.start, span.end)
                for box in boxes:
                    page.add_redact_annot(fitz.Rect(*box), fill=fill_color)
                    page_redactions += 1

            if page_redactions:
                page.apply_redactions()
                redaction_boxes += page_redactions
                pages_with_redactions += 1

        result_bytes = doc.tobytes(garbage=4, deflate=True, clean=True)
        summary = RedactionSummary(
            pages_processed=len(page_text),
            pages_with_redactions=pages_with_redactions,
            redaction_boxes=redaction_boxes,
        )
        return result_bytes, summary
    finally:
        doc.close()

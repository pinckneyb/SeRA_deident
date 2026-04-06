from __future__ import annotations

import fitz

from .types import PageText, WordToken


def extract_page_text_with_tokens(doc: fitz.Document) -> list[PageText]:
    pages: list[PageText] = []
    for page_index in range(doc.page_count):
        page = doc[page_index]
        words = page.get_text("words")
        words = sorted(words, key=lambda w: (w[5], w[6], w[7], w[1], w[0]))

        tokens: list[WordToken] = []
        parts: list[str] = []
        cursor = 0

        for word in words:
            x0, y0, x1, y1, text, *_ = word
            if not text:
                continue

            if parts:
                parts.append(" ")
                cursor += 1

            start = cursor
            parts.append(text)
            cursor += len(text)
            end = cursor

            tokens.append(
                WordToken(
                    text=text,
                    start=start,
                    end=end,
                    bbox=(float(x0), float(y0), float(x1), float(y1)),
                )
            )

        pages.append(
            PageText(
                page_number=page_index,
                text="".join(parts),
                tokens=tokens,
            )
        )
    return pages


def has_extractable_text(pdf_bytes: bytes) -> bool:
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        for page in doc:
            text = page.get_text("text").strip()
            if text:
                return True
        return False
    finally:
        doc.close()

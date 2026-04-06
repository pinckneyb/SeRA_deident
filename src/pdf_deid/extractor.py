from __future__ import annotations

import re

import fitz


KEY_VALUE_RE = re.compile(r"^\s*([^:\n]{1,80}):\s*(.+?)\s*$")


def extract_from_redacted_pdf(pdf_bytes: bytes) -> dict:
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        pages: list[dict] = []
        key_values: dict[str, list[str]] = {}

        for index, page in enumerate(doc):
            text = page.get_text("text")
            pages.append({"page_number": index, "text": text})

            for line in text.splitlines():
                m = KEY_VALUE_RE.match(line)
                if not m:
                    continue
                key = m.group(1).strip()
                value = m.group(2).strip()
                key_values.setdefault(key, []).append(value)

        joined_text = "\n".join(page["text"] for page in pages)
        return {
            "page_count": doc.page_count,
            "pages": pages,
            "key_values": key_values,
            "full_text": joined_text,
        }
    finally:
        doc.close()

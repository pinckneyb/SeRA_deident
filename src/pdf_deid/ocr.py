from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from .pdf_text import has_extractable_text


def is_ocr_available() -> bool:
    return shutil.which("ocrmypdf") is not None


def ensure_searchable_pdf(pdf_bytes: bytes, force_ocr: bool = False, ocr_language: str = "eng") -> bytes:
    needs_ocr = force_ocr or not has_extractable_text(pdf_bytes)
    if not needs_ocr:
        return pdf_bytes

    if not is_ocr_available():
        raise RuntimeError("OCR required but 'ocrmypdf' is not installed or not on PATH.")

    with tempfile.TemporaryDirectory() as tmp_dir:
        in_path = Path(tmp_dir) / "input.pdf"
        out_path = Path(tmp_dir) / "ocr.pdf"
        in_path.write_bytes(pdf_bytes)

        cmd = [
            "ocrmypdf",
            "--skip-text",
            "--language",
            ocr_language,
            str(in_path),
            str(out_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(
                "OCRmyPDF failed with code "
                f"{result.returncode}: {result.stderr.strip() or result.stdout.strip()}"
            )

        return out_path.read_bytes()

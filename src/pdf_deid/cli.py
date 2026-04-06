from __future__ import annotations

import argparse
import json
from pathlib import Path

from .pipeline import DeidentifyPipeline, ProcessOptions


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="De-identify PDFs and extract de-identified data.")
    parser.add_argument("input", type=Path, help="Input PDF file path")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("out"),
        help="Directory for redacted PDF and JSON outputs",
    )
    parser.add_argument("--language", default="en", help="PII detection language")
    parser.add_argument("--score-threshold", type=float, default=0.45, help="PII score threshold")
    parser.add_argument("--force-ocr", action="store_true", help="Force OCR before de-identification")
    parser.add_argument("--ocr-language", default="eng", help="OCR language for OCRmyPDF")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    input_path: Path = args.input
    output_dir: Path = args.output_dir

    if not input_path.exists():
        raise SystemExit(f"Input file does not exist: {input_path}")

    output_dir.mkdir(parents=True, exist_ok=True)
    pdf_bytes = input_path.read_bytes()

    pipeline = DeidentifyPipeline()
    result = pipeline.process_pdf(
        pdf_bytes,
        ProcessOptions(
            language=args.language,
            score_threshold=args.score_threshold,
            force_ocr=args.force_ocr,
            ocr_language=args.ocr_language,
        ),
    )

    stem = input_path.stem
    redacted_pdf_path = output_dir / f"{stem}.redacted.pdf"
    extracted_json_path = output_dir / f"{stem}.extracted.json"
    report_json_path = output_dir / f"{stem}.report.json"

    redacted_pdf_path.write_bytes(result.redacted_pdf_bytes)
    extracted_json_path.write_text(json.dumps(result.extracted, indent=2), encoding="utf-8")
    report_json_path.write_text(
        json.dumps({"summary": result.summary, "detections": result.detections}, indent=2),
        encoding="utf-8",
    )

    print(f"Redacted PDF: {redacted_pdf_path}")
    print(f"Extracted data: {extracted_json_path}")
    print(f"Redaction report: {report_json_path}")


if __name__ == "__main__":
    main()

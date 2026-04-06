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
    parser.add_argument(
        "--use-llm-second-pass",
        action="store_true",
        help="Enable optional LLM-based second-pass PII detection",
    )
    parser.add_argument(
        "--llm-endpoint",
        default="http://127.0.0.1:1234/v1/chat/completions",
        help="LLM endpoint (LM Studio OpenAI-compatible recommended)",
    )
    parser.add_argument("--llm-model", default=None, help="Model id for the endpoint")
    parser.add_argument("--llm-api-key", default=None, help="Optional API key")
    parser.add_argument("--llm-timeout-sec", type=int, default=45, help="LLM request timeout in seconds")
    parser.add_argument(
        "--llm-confidence-threshold",
        type=float,
        default=0.6,
        help="Minimum LLM confidence score",
    )
    parser.add_argument(
        "--llm-max-chars",
        type=int,
        default=12000,
        help="Maximum per-page characters sent to LLM",
    )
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
            use_llm_second_pass=args.use_llm_second_pass,
            llm_endpoint=args.llm_endpoint,
            llm_model=args.llm_model,
            llm_api_key=args.llm_api_key,
            llm_timeout_sec=args.llm_timeout_sec,
            llm_confidence_threshold=args.llm_confidence_threshold,
            llm_max_chars=args.llm_max_chars,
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

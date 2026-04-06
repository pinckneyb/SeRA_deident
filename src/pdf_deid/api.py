from __future__ import annotations

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile

from .llm_second_pass import LLMSecondPassDetector, LLMSecondPassOptions
from .pipeline import DeidentifyPipeline, ProcessOptions


app = FastAPI(title="PDF De-identification API", version="0.1.0")
pipeline = DeidentifyPipeline()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/health/llm")
def llm_health(
    endpoint: str | None = Query(None),
    model: str | None = Query(None),
    api_key: str | None = Query(None),
    timeout_sec: int | None = Query(None, ge=1, le=120),
) -> dict:
    opts = LLMSecondPassOptions.from_env()
    opts.enabled = True
    if endpoint:
        opts.endpoint = endpoint
    if model:
        opts.model = model
    if api_key:
        opts.api_key = api_key
    if timeout_sec:
        opts.timeout_sec = timeout_sec

    detector = LLMSecondPassDetector(options=opts)
    return detector.check_health()


@app.post("/process")
async def process(
    file: UploadFile = File(...),
    language: str = Form("en"),
    score_threshold: float = Form(0.45),
    force_ocr: bool = Form(False),
    ocr_language: str = Form("eng"),
    use_llm_second_pass: bool = Form(False),
    llm_endpoint: str = Form("http://127.0.0.1:1234/v1/chat/completions"),
    llm_model: str | None = Form(None),
    llm_api_key: str | None = Form(None),
    llm_timeout_sec: int = Form(45),
    llm_confidence_threshold: float = Form(0.6),
    llm_max_chars: int = Form(12000),
    include_pdf_base64: bool = Form(False),
) -> dict:
    if file.content_type not in {"application/pdf", "application/octet-stream"}:
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    pdf_bytes = await file.read()
    if not pdf_bytes:
        raise HTTPException(status_code=400, detail="Empty file.")

    try:
        result = pipeline.process_pdf(
            pdf_bytes,
            ProcessOptions(
                language=language,
                score_threshold=score_threshold,
                force_ocr=force_ocr,
                ocr_language=ocr_language,
                use_llm_second_pass=use_llm_second_pass,
                llm_endpoint=llm_endpoint,
                llm_model=llm_model,
                llm_api_key=llm_api_key,
                llm_timeout_sec=llm_timeout_sec,
                llm_confidence_threshold=llm_confidence_threshold,
                llm_max_chars=llm_max_chars,
            ),
        )
        return result.to_dict(include_pdf_base64=include_pdf_base64)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc

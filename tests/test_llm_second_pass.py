from pdf_deid.llm_second_pass import (
    extract_model_ids,
    models_endpoint_from_chat_endpoint,
    parse_llm_span_response,
)


def test_parse_llm_span_response_with_offsets() -> None:
    source = "Patient Name: John Doe\nEmail: john@example.com"
    content = """
    {
      "spans": [
        {"entity_type": "PERSON", "confidence": 0.91, "start": 14, "end": 22, "quote": "John Doe"},
        {"entity_type": "EMAIL_ADDRESS", "confidence": 0.88, "start": 30, "end": 46, "quote": "john@example.com"}
      ]
    }
    """
    findings = parse_llm_span_response(content=content, source_text=source, confidence_threshold=0.6)
    assert len(findings) == 2
    assert findings[0].entity_type == "PERSON"
    assert findings[1].entity_type == "EMAIL_ADDRESS"


def test_parse_llm_span_response_quote_fallback() -> None:
    source = "SSN: 123-45-6789"
    content = """
    ```json
    {
      "spans": [
        {"entity_type": "SSN", "confidence": 0.95, "quote": "123-45-6789"}
      ]
    }
    ```
    """
    findings = parse_llm_span_response(content=content, source_text=source, confidence_threshold=0.5)
    assert len(findings) == 1
    assert findings[0].entity_type == "US_SSN"
    assert source[findings[0].start : findings[0].end] == "123-45-6789"


def test_models_endpoint_resolution() -> None:
    endpoint = "http://127.0.0.1:1234/v1/chat/completions"
    assert models_endpoint_from_chat_endpoint(endpoint) == "http://127.0.0.1:1234/v1/models"

    endpoint2 = "http://127.0.0.1:1234/api/v1/chat"
    assert models_endpoint_from_chat_endpoint(endpoint2) == "http://127.0.0.1:1234/api/v1/models"


def test_extract_model_ids() -> None:
    payload = {"data": [{"id": "gpt-oss-20b"}, {"id": "qwen"}]}
    assert extract_model_ids(payload) == ["gpt-oss-20b", "qwen"]

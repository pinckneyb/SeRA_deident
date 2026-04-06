from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass
from typing import Any
from urllib import error, request
from urllib.parse import urlsplit, urlunsplit

from .pii_engine import PIIFinding


logger = logging.getLogger(__name__)

ALLOWED_ENTITY_TYPES = {
    "PERSON",
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "US_SSN",
    "LOCATION",
    "DATE_TIME",
    "ORGANIZATION",
    "ID_NUMBER",
    "MEDICAL_RECORD_NUMBER",
}

ENTITY_ALIASES = {
    "EMAIL": "EMAIL_ADDRESS",
    "EMAIL_ADDR": "EMAIL_ADDRESS",
    "PHONE": "PHONE_NUMBER",
    "SSN": "US_SSN",
    "SOCIAL_SECURITY_NUMBER": "US_SSN",
    "NAME": "PERSON",
    "ADDRESS": "LOCATION",
    "DATE": "DATE_TIME",
    "MRN": "MEDICAL_RECORD_NUMBER",
}


@dataclass(slots=True)
class LLMSecondPassOptions:
    enabled: bool = False
    endpoint: str = "http://127.0.0.1:1234/v1/chat/completions"
    model: str | None = None
    api_key: str | None = None
    timeout_sec: int = 45
    confidence_threshold: float = 0.6
    max_chars: int = 12000

    @classmethod
    def from_env(cls) -> "LLMSecondPassOptions":
        enabled = os.getenv("LLM_SECOND_PASS", "false").lower() in {"1", "true", "yes", "on"}
        endpoint = os.getenv("LLM_ENDPOINT", cls.endpoint)
        model = os.getenv("LLM_MODEL")
        api_key = os.getenv("LLM_API_KEY")
        timeout_sec = int(os.getenv("LLM_TIMEOUT_SEC", str(cls.timeout_sec)))
        confidence_threshold = float(os.getenv("LLM_CONFIDENCE_THRESHOLD", str(cls.confidence_threshold)))
        max_chars = int(os.getenv("LLM_MAX_CHARS", str(cls.max_chars)))
        return cls(
            enabled=enabled,
            endpoint=endpoint,
            model=model,
            api_key=api_key,
            timeout_sec=timeout_sec,
            confidence_threshold=confidence_threshold,
            max_chars=max_chars,
        )


class LLMSecondPassDetector:
    def __init__(self, options: LLMSecondPassOptions | None = None) -> None:
        self.options = options or LLMSecondPassOptions.from_env()

    def detect(self, text: str, language: str = "en") -> list[PIIFinding]:
        opts = self.options
        if not opts.enabled:
            return []
        if not text.strip():
            return []

        clipped_text = text[: opts.max_chars]
        content = self._call_model(clipped_text, language=language)
        if not content:
            return []
        return parse_llm_span_response(
            content=content,
            source_text=clipped_text,
            confidence_threshold=opts.confidence_threshold,
        )

    def _call_model(self, text: str, language: str) -> str | None:
        opts = self.options
        system_prompt = (
            "You are a strict PII detector for compliance workflows. "
            "Return JSON only, no markdown."
        )
        user_prompt = (
            "Detect PII/PHI in the text and return this JSON schema exactly:\n"
            '{"spans":[{"entity_type":"PERSON|EMAIL_ADDRESS|PHONE_NUMBER|US_SSN|LOCATION|DATE_TIME|ORGANIZATION|ID_NUMBER|MEDICAL_RECORD_NUMBER",'
            '"confidence":0.0,"start":0,"end":0,"quote":"exact text"}]}\n'
            "Rules:\n"
            "1) start/end must be 0-based character offsets in the provided text.\n"
            "2) quote must exactly match source text for each span.\n"
            "3) Omit uncertain detections.\n"
            f"4) Language: {language}\n"
            "TEXT_START\n"
            f"{text}\n"
            "TEXT_END"
        )

        payload: dict[str, Any] = {
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0,
            "max_tokens": 1200,
        }
        if opts.model:
            payload["model"] = opts.model

        headers = {"Content-Type": "application/json"}
        if opts.api_key:
            headers["Authorization"] = f"Bearer {opts.api_key}"

        try:
            req = request.Request(
                opts.endpoint,
                data=json.dumps(payload).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with request.urlopen(req, timeout=opts.timeout_sec) as resp:
                body = resp.read().decode("utf-8", errors="replace")
        except (error.URLError, TimeoutError, ValueError) as exc:
            logger.warning("LLM second pass unavailable. Falling back to Presidio-only: %s", exc)
            return None

        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            logger.warning("LLM endpoint returned non-JSON response. Falling back to Presidio-only.")
            return None

        # OpenAI-compatible
        if isinstance(data.get("choices"), list) and data["choices"]:
            message = data["choices"][0].get("message", {})
            if isinstance(message, dict):
                content = message.get("content")
                if isinstance(content, str):
                    return content
        # LM Studio API fallback
        if isinstance(data.get("message"), dict) and isinstance(data["message"].get("content"), str):
            return data["message"]["content"]
        if isinstance(data.get("content"), str):
            return data["content"]
        if isinstance(data.get("output_text"), str):
            return data["output_text"]

        logger.warning("LLM response shape not recognized. Falling back to Presidio-only.")
        return None

    def check_health(self) -> dict:
        opts = self.options
        models_endpoint = models_endpoint_from_chat_endpoint(opts.endpoint)
        headers = {}
        if opts.api_key:
            headers["Authorization"] = f"Bearer {opts.api_key}"

        try:
            req = request.Request(models_endpoint, headers=headers, method="GET")
            with request.urlopen(req, timeout=opts.timeout_sec) as resp:
                body = resp.read().decode("utf-8", errors="replace")
            data = json.loads(body)
        except Exception as exc:  # noqa: BLE001
            return {
                "ok": False,
                "reachable": False,
                "endpoint": opts.endpoint,
                "models_endpoint": models_endpoint,
                "requested_model": opts.model,
                "model_available": False,
                "error": str(exc),
            }

        model_ids = extract_model_ids(data)
        model_available = True
        if opts.model:
            model_available = opts.model in model_ids

        return {
            "ok": model_available,
            "reachable": True,
            "endpoint": opts.endpoint,
            "models_endpoint": models_endpoint,
            "requested_model": opts.model,
            "model_available": model_available,
            "available_models": model_ids,
        }


def parse_llm_span_response(
    content: str,
    source_text: str,
    confidence_threshold: float,
) -> list[PIIFinding]:
    parsed = _extract_json(content)
    if not parsed:
        return []

    raw_spans = parsed.get("spans")
    if not isinstance(raw_spans, list):
        return []

    findings: list[PIIFinding] = []
    seen: set[tuple[int, int, str]] = set()

    for item in raw_spans:
        if not isinstance(item, dict):
            continue

        entity = normalize_entity_type(item.get("entity_type"))
        if entity not in ALLOWED_ENTITY_TYPES:
            continue

        try:
            confidence = float(item.get("confidence", 0))
        except (TypeError, ValueError):
            continue
        if confidence < confidence_threshold:
            continue

        start, end = _resolve_offsets(item, source_text)
        if start is None or end is None:
            continue
        if start < 0 or end > len(source_text) or end <= start:
            continue

        key = (start, end, entity)
        if key in seen:
            continue
        seen.add(key)

        findings.append(
            PIIFinding(
                start=start,
                end=end,
                entity_type=entity,
                score=confidence,
            )
        )

    findings.sort(key=lambda f: (f.start, f.end, f.entity_type))
    return findings


def normalize_entity_type(raw_entity: object) -> str:
    if not isinstance(raw_entity, str):
        return ""
    key = raw_entity.strip().upper().replace(" ", "_")
    if key in ALLOWED_ENTITY_TYPES:
        return key
    return ENTITY_ALIASES.get(key, "")


def _resolve_offsets(item: dict[str, Any], source_text: str) -> tuple[int | None, int | None]:
    start = item.get("start")
    end = item.get("end")
    if isinstance(start, int) and isinstance(end, int):
        return start, end

    quote = item.get("quote")
    if not isinstance(quote, str):
        return None, None
    quote = quote.strip()
    if not quote:
        return None, None

    idx = source_text.find(quote)
    if idx >= 0:
        return idx, idx + len(quote)

    lower_src = source_text.lower()
    lower_quote = quote.lower()
    idx = lower_src.find(lower_quote)
    if idx >= 0:
        return idx, idx + len(quote)

    return None, None


def _extract_json(content: str) -> dict[str, Any] | None:
    text = content.strip()
    if not text:
        return None

    fence_match = re.search(r"```(?:json)?\s*(\{[\s\S]*\})\s*```", text, flags=re.IGNORECASE)
    if fence_match:
        text = fence_match.group(1).strip()

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    first = text.find("{")
    last = text.rfind("}")
    if first >= 0 and last > first:
        fragment = text[first : last + 1]
        try:
            parsed = json.loads(fragment)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            return None
    return None


def models_endpoint_from_chat_endpoint(endpoint: str) -> str:
    parts = urlsplit(endpoint)
    path = parts.path

    replacements = (
        ("/v1/chat/completions", "/v1/models"),
        ("/api/v1/chat/completions", "/api/v1/models"),
        ("/api/v1/chat", "/api/v1/models"),
        ("/chat/completions", "/models"),
        ("/completions", "/models"),
    )
    for src, dst in replacements:
        if path.endswith(src):
            path = path[: -len(src)] + dst
            break
    else:
        if path.endswith("/"):
            path = path + "models"
        else:
            path = path + "/models"

    return urlunsplit((parts.scheme, parts.netloc, path, parts.query, parts.fragment))


def extract_model_ids(payload: object) -> list[str]:
    if isinstance(payload, dict):
        if isinstance(payload.get("data"), list):
            out = []
            for item in payload["data"]:
                if isinstance(item, dict):
                    model_id = item.get("id")
                    if isinstance(model_id, str):
                        out.append(model_id)
                elif isinstance(item, str):
                    out.append(item)
            return out

        if isinstance(payload.get("models"), list):
            out = []
            for item in payload["models"]:
                if isinstance(item, dict):
                    model_id = item.get("id") or item.get("name")
                    if isinstance(model_id, str):
                        out.append(model_id)
                elif isinstance(item, str):
                    out.append(item)
            return out
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, str)]
    return []

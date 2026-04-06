from __future__ import annotations

import logging
import os
from dataclasses import dataclass

from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer, RecognizerRegistry
from presidio_analyzer.nlp_engine import NlpEngineProvider


logger = logging.getLogger(__name__)


@dataclass(slots=True)
class PIIFinding:
    start: int
    end: int
    entity_type: str
    score: float

    def to_dict(self) -> dict:
        return {
            "start": self.start,
            "end": self.end,
            "entity_type": self.entity_type,
            "score": self.score,
        }


class PIIDetector:
    def __init__(self) -> None:
        self.analyzer = self._build_analyzer()

    def _build_analyzer(self) -> AnalyzerEngine:
        spacy_model = os.getenv("PRESIDIO_SPACY_MODEL", "en_core_web_sm")
        nlp_configuration = {
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "en", "model_name": spacy_model}],
        }
        try:
            provider = NlpEngineProvider(nlp_configuration=nlp_configuration)
            nlp_engine = provider.create_engine()
            return AnalyzerEngine(nlp_engine=nlp_engine, supported_languages=["en"])
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Falling back to regex-only PII recognizers because spaCy model initialization failed: %s",
                exc,
            )
            return self._regex_fallback_analyzer()

    def _regex_fallback_analyzer(self) -> AnalyzerEngine:
        registry = RecognizerRegistry()

        email = Pattern(name="email", regex=r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", score=0.85)
        phone = Pattern(
            name="phone",
            regex=r"\b(?:\+?1[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)\d{3}[-.\s]?\d{4}\b",
            score=0.6,
        )
        ssn = Pattern(name="ssn", regex=r"\b\d{3}-\d{2}-\d{4}\b", score=0.8)
        card = Pattern(name="credit_card", regex=r"\b(?:\d[ -]*?){13,19}\b", score=0.55)

        registry.add_recognizer(PatternRecognizer(supported_entity="EMAIL_ADDRESS", patterns=[email]))
        registry.add_recognizer(PatternRecognizer(supported_entity="PHONE_NUMBER", patterns=[phone]))
        registry.add_recognizer(PatternRecognizer(supported_entity="US_SSN", patterns=[ssn]))
        registry.add_recognizer(PatternRecognizer(supported_entity="CREDIT_CARD", patterns=[card]))

        return AnalyzerEngine(registry=registry, nlp_engine=None, supported_languages=["en"])

    def detect(self, text: str, language: str = "en", score_threshold: float = 0.45) -> list[PIIFinding]:
        if not text.strip():
            return []

        results = self.analyzer.analyze(
            text=text,
            language=language,
            score_threshold=score_threshold,
        )
        findings = [
            PIIFinding(
                start=result.start,
                end=result.end,
                entity_type=result.entity_type,
                score=float(result.score),
            )
            for result in results
        ]
        findings.sort(key=lambda f: (f.start, f.end))
        return findings

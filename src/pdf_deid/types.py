from __future__ import annotations

from dataclasses import asdict, dataclass


BBox = tuple[float, float, float, float]


@dataclass(slots=True)
class WordToken:
    text: str
    start: int
    end: int
    bbox: BBox


@dataclass(slots=True)
class PageText:
    page_number: int
    text: str
    tokens: list[WordToken]


@dataclass(slots=True)
class PIISpan:
    page_number: int
    start: int
    end: int
    entity_type: str
    score: float
    source: str = "presidio"


@dataclass(slots=True)
class RedactionSummary:
    pages_processed: int
    pages_with_redactions: int
    redaction_boxes: int

    def to_dict(self) -> dict:
        return asdict(self)

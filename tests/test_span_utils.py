from pdf_deid.span_utils import boxes_for_span, merge_overlapping_boxes
from pdf_deid.types import WordToken


def test_merge_overlapping_boxes() -> None:
    boxes = [
        (10.0, 10.0, 20.0, 20.0),
        (19.8, 10.2, 30.0, 20.0),
        (100.0, 100.0, 120.0, 120.0),
    ]
    merged = merge_overlapping_boxes(boxes)
    assert len(merged) == 2
    assert merged[0][0] <= 10.0
    assert merged[0][2] >= 30.0


def test_boxes_for_span_uses_intersection() -> None:
    tokens = [
        WordToken(text="John", start=0, end=4, bbox=(1, 1, 2, 2)),
        WordToken(text="Doe", start=5, end=8, bbox=(3, 1, 4, 2)),
        WordToken(text="email", start=9, end=14, bbox=(5, 1, 6, 2)),
    ]
    boxes = boxes_for_span(tokens, start=5, end=12)
    assert len(boxes) == 1
    x0, _, x1, _ = boxes[0]
    assert x0 <= 3
    assert x1 >= 6

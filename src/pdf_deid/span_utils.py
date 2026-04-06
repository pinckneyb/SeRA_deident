from __future__ import annotations

from .types import BBox, WordToken


def boxes_for_span(tokens: list[WordToken], start: int, end: int) -> list[BBox]:
    if end <= start:
        return []

    boxes: list[BBox] = []
    for token in tokens:
        if token.end <= start:
            continue
        if token.start >= end:
            break
        boxes.append(token.bbox)
    return merge_overlapping_boxes(boxes)


def merge_overlapping_boxes(boxes: list[BBox], margin: float = 1.5) -> list[BBox]:
    if not boxes:
        return []

    sorted_boxes = sorted(boxes, key=lambda b: (b[1], b[0], b[3], b[2]))
    merged: list[list[float]] = [list(sorted_boxes[0])]

    for x0, y0, x1, y1 in sorted_boxes[1:]:
        last = merged[-1]
        overlaps_x = x0 <= last[2] + margin and x1 >= last[0] - margin
        overlaps_y = y0 <= last[3] + margin and y1 >= last[1] - margin

        if overlaps_x and overlaps_y:
            last[0] = min(last[0], x0)
            last[1] = min(last[1], y0)
            last[2] = max(last[2], x1)
            last[3] = max(last[3], y1)
        else:
            merged.append([x0, y0, x1, y1])

    return [tuple(m) for m in merged]  # type: ignore[return-value]

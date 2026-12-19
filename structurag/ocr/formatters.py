"""
OCR Formatters & Heuristics
===========================
Formatting utilities for Markdown generation, bounding box injection,
and block-level typography classification.
"""

from __future__ import annotations

import json
from .models import OcrResult


def _classify_block(text: str) -> str:
    """
    Heuristic block-type classifier.
    Short all-caps lines or lines ending with ':' become headings.
    """
    stripped = text.strip()
    if not stripped:
        return "line"
    if len(stripped) <= 60 and (stripped.isupper() or stripped.endswith(":")):
        return "heading"
    return "line"


def apply_layout_headings(blocks: list, layout_blocks: list[dict]) -> list:
    """
    Promote lines inside Indra "Section-Header" layout regions to headings.
    The layout model is far more reliable than the text heuristic above, which
    stays as the fallback when no layout regions are available.
    """
    regions = [
        b["bbox"] for b in (layout_blocks or [])
        if b.get("label") == "Section-Header" and len(b.get("bbox") or []) == 4
    ]
    for block in blocks:
        cx = block.bbox.x + block.bbox.width / 2
        cy = block.bbox.y + block.bbox.height / 2
        if any(x0 - 4 <= cx <= x1 + 4 and y0 - 4 <= cy <= y1 + 4 for x0, y0, x1, y1 in regions):
            block.block_type = "heading"
    return blocks


def markdown_with_bboxes(result: OcrResult) -> str:
    """
    Render an ``OcrResult`` to Markdown with inline ``<span data-bbox='…'>``
    tags so the frontend can draw highlight overlays on the original scan.
    """
    parts: list[str] = []
    for page_idx, page_blocks in enumerate(result.pages):
        parts.append(f"## Page {page_idx + 1}\n")
        for block in page_blocks:
            line = block.text.strip()
            if not line:
                continue
            bbox_json = json.dumps(block.bbox.to_dict())
            if block.block_type == "table" and block.html:
                parts.append(f"<div data-bbox='{bbox_json}'>\n{block.html}\n</div>\n")
                continue
            span = f"<span data-bbox='{bbox_json}'>{line}</span>"
            if block.block_type == "heading":
                parts.append(f"### {span}\n")
            else:
                parts.append(f"{span}\n")
        parts.append("\n")
    return "\n".join(parts)

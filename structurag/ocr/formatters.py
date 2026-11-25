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
            span = f"<span data-bbox='{bbox_json}'>{line}</span>"
            if block.block_type == "heading":
                parts.append(f"### {span}\n")
            else:
                parts.append(f"{span}\n")
        parts.append("\n")
    return "\n".join(parts)

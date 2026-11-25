"""
OCR Pipeline (Backward Compatibility Re-export Shim)
====================================================
Re-exports OCR engine, data models, and formatters from their dedicated modules:
- ``structurag.ocr.models``: Data structures (BoundingBox, TextBlock, OcrResult)
- ``structurag.ocr.formatters``: Formatting & heuristics (_classify_block, markdown_with_bboxes)
- ``structurag.ocr.engine``: ONNX runtime engine wrapper (IndraOcrEngine, SuryaOcrEngine)
"""

from __future__ import annotations

from .models import BoundingBox, OcrResult, TextBlock
from .formatters import _classify_block, markdown_with_bboxes
from .engine import IndraOcrEngine, SuryaOcrEngine

__all__ = [
    "BoundingBox",
    "IndraOcrEngine",
    "OcrResult",
    "SuryaOcrEngine",
    "TextBlock",
    "_classify_block",
    "markdown_with_bboxes",
]

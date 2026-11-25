"""OCR sub-package."""

from structurag.ocr.models import BoundingBox, OcrResult, TextBlock
from structurag.ocr.formatters import _classify_block, markdown_with_bboxes
from structurag.ocr.engine import IndraOcrEngine, SuryaOcrEngine

__all__ = [
    "BoundingBox",
    "IndraOcrEngine",
    "OcrResult",
    "SuryaOcrEngine",
    "TextBlock",
    "_classify_block",
    "markdown_with_bboxes",
]

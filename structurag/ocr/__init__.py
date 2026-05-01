"""OCR sub-package."""

from structurag.ocr.pipeline import (
    BoundingBox,
    OcrResult,
    SuryaOcrEngine,
    TextBlock,
    markdown_with_bboxes,
)

__all__ = [
    "BoundingBox",
    "OcrResult",
    "SuryaOcrEngine",
    "TextBlock",
    "markdown_with_bboxes",
]

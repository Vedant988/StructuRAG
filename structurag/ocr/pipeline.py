"""
OCR Pipeline
============
Uses Surya OCR (datalab-to/surya) to digitise handwritten / printed Malayalam
archival documents.

This version targets the **Predictor-based API** of surya (v0.8+):

    from surya.models import load_predictors
    predictors = load_predictors(device="cpu")          # { "detection": ..., "recognition": ..., ... }
    results = predictors["recognition"](images, det_predictor=predictors["detection"])
    # results: List[OCRResult]  — each has .text_lines: List[TextLine]
    # TextLine has: .text, .bbox [x1,y1,x2,y2], .confidence

Output contract
---------------
``OcrResult``  — per-document structured output containing:
    • ``markdown``  — full Markdown reconstruction of the page text
    • ``blocks``    — list of ``TextBlock`` (text, bounding box, confidence)

The bounding boxes are preserved so the RAG layer can attach them as node
metadata for visual grounding and traceability.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image

import structurag.progress as prog

logger = logging.getLogger(__name__)


# ── Data models ────────────────────────────────────────────────────────────────

@dataclass
class BoundingBox:
    """Axis-aligned bounding box in pixel coordinates (origin = top-left)."""

    x: float
    y: float
    width: float
    height: float

    @classmethod
    def from_surya(cls, bbox: list[float]) -> "BoundingBox":
        """Convert a Surya ``[x1, y1, x2, y2]`` bbox to this representation."""
        x1, y1, x2, y2 = bbox
        return cls(x=x1, y=y1, width=x2 - x1, height=y2 - y1)

    def to_dict(self) -> dict[str, float]:
        return {"x": self.x, "y": self.y, "width": self.width, "height": self.height}


@dataclass
class TextBlock:
    """A single recognised text segment with positional metadata."""

    text: str
    bbox: BoundingBox
    confidence: float
    block_type: str = "line"      # line | heading
    page: int = 0


@dataclass
class OcrResult:
    """Per-document OCR output."""

    source_path: str
    pages: list[list[TextBlock]] = field(default_factory=list)

    @property
    def markdown(self) -> str:
        """Render all pages to a single Markdown string."""
        parts: list[str] = []
        for page_idx, page_blocks in enumerate(self.pages):
            parts.append(f"## Page {page_idx + 1}\n")
            for block in page_blocks:
                line = block.text.strip()
                if not line:
                    continue
                if block.block_type == "heading":
                    parts.append(f"### {line}\n")
                else:
                    parts.append(f"{line}\n")
            parts.append("\n")
        return "\n".join(parts)

    def flat_blocks(self) -> list[TextBlock]:
        """Return all blocks across all pages as a flat list."""
        return [b for page in self.pages for b in page]


# ── OCR engine wrapper ─────────────────────────────────────────────────────────

class SuryaOcrEngine:
    """
    Thin wrapper around the Surya OCR library (datalab-to/surya, v0.8+ API).

    Surya uses a unified ``load_predictors()`` factory that returns a dict of
    specialised predictors:
        ``"detection"``   — text-line bounding-box detection
        ``"recognition"`` — sequence-to-sequence text generation

    Recognition is done in one call by passing ``det_predictor`` so that Surya
    handles the two-stage pipeline internally.

    IMPORTANT: Surya's RecognitionPredictor is NOT thread-safe — its internal
    ``kv_cache`` is corrupted if two threads call it concurrently.  A class-level
    lock serialises all OCR runs across all instances / requests.

    Parameters
    ----------
    device : str
        ``"cpu"`` or ``"cuda"``.
    langs : list[str]
        ISO 639-1 language codes hint.  Malayalam = ``"ml"``.
    """

    _predictors: dict[str, Any] | None = None
    _ocr_lock: threading.Lock = threading.Lock()   # one OCR run at a time

    def __init__(self, device: str = "cpu", langs: list[str] | None = None) -> None:
        self.device = device
        self.langs = langs or ["ml", "en"]

    # ── Lazy model loading ─────────────────────────────────────────────────────

    def _load(self) -> dict[str, Any]:
        if SuryaOcrEngine._predictors is not None:
            return SuryaOcrEngine._predictors

        logger.info("Loading Surya predictors (first call — may take 30-60 s)…")
        try:
            from surya.models import load_predictors
            SuryaOcrEngine._predictors = load_predictors(device=self.device)
            logger.info(
                "Surya predictors loaded: %s",
                list(SuryaOcrEngine._predictors.keys()),
            )
        except ImportError as exc:
            raise RuntimeError(
                "surya is not installed. Run: pip install git+https://github.com/datalab-to/surya.git"
            ) from exc

        return SuryaOcrEngine._predictors

    # ── Public API ─────────────────────────────────────────────────────────────

    def run(self, image_paths: list[Path], job_id: str | None = None) -> list[OcrResult]:
        """
        Run full OCR on a list of image files.
        Returns one ``OcrResult`` per input image.

        Uses a class-level lock to prevent concurrent calls into Surya, whose
        internal ``kv_cache`` is not thread-safe.
        """
        # If another job is already running, tell the user we're waiting
        if SuryaOcrEngine._ocr_lock.locked():
            prog.stage(job_id, "queued",
                       "Another OCR job is running — waiting in queue…")
            logger.info("Job %s waiting for OCR lock…", job_id)

        with SuryaOcrEngine._ocr_lock:
            prog.stage(job_id, "loading_models", "Loading Surya OCR models…")
            predictors = self._load()
            prog.stage(job_id, "models_ready", "Models loaded ✓")
            images = [Image.open(p).convert("RGB") for p in image_paths]
            prog.stage(job_id, "ocr_running", "Detecting text regions (SegFormer)…")
            results = self._run_surya(images, image_paths, predictors)

        total_lines = sum(len(r.flat_blocks()) for r in results)
        prog.stage(job_id, "ocr_complete",
                   f"OCR complete — {total_lines} text line(s) extracted",
                   lines=total_lines)
        return results

    def run_single(self, image_path: Path, job_id: str | None = None) -> OcrResult:
        """Convenience wrapper for a single image."""
        return self.run([image_path], job_id=job_id)[0]

    # ── Internal pipeline ──────────────────────────────────────────────────────

    def _run_surya(
        self,
        images: list[Image.Image],
        paths: list[Path],
        predictors: dict[str, Any],
    ) -> list[OcrResult]:
        """
        Invoke Surya's recognition predictor.

        The RecognitionPredictor accepts an optional ``det_predictor`` so it
        internally runs detection then recognition in a single batched call.
        """
        rec_predictor = predictors["recognition"]
        det_predictor = predictors["detection"]

        # Single batched call: detection + recognition together
        ocr_results = rec_predictor(
            images,
            det_predictor=det_predictor,
        )

        results: list[OcrResult] = []
        for img_idx, ocr_result in enumerate(ocr_results):
            blocks: list[TextBlock] = []
            for text_line in ocr_result.text_lines:
                # Surya TextLine attrs: .text, .bbox [x1,y1,x2,y2], .confidence
                bbox = BoundingBox.from_surya(text_line.bbox)
                block_type = _classify_block(text_line.text)
                blocks.append(
                    TextBlock(
                        text=text_line.text,
                        bbox=bbox,
                        confidence=getattr(text_line, "confidence", 1.0),
                        block_type=block_type,
                        page=0,
                    )
                )

            result = OcrResult(source_path=str(paths[img_idx]), pages=[blocks])
            results.append(result)
            logger.info(
                "OCR complete — %s: %d text lines extracted.",
                paths[img_idx].name,
                len(blocks),
            )

        return results


# ── Helpers ────────────────────────────────────────────────────────────────────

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
    import json

    parts: list[str] = []
    for page_idx, page_blocks in enumerate(result.pages):
        parts.append(f"## Page {page_idx + 1}\n")
        for block in page_blocks:
            line = block.text.strip()
            if not line:
                continue
            bbox_json = json.dumps(block.bbox.to_dict())
            span = f'<span data-bbox=\'{bbox_json}\'>{line}</span>'
            if block.block_type == "heading":
                parts.append(f"### {span}\n")
            else:
                parts.append(f"{span}\n")
        parts.append("\n")
    return "\n".join(parts)

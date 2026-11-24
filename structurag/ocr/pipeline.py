"""
OCR Pipeline (Powered by Indra OCR)
====================================
Uses Datalab Indra OCR (indra-ocr) to digitise handwritten and printed Indic
and multilingual archival documents on standard CPUs via ONNX Runtime.

Why Indra OCR?
--------------
• Ultra-lightweight: ~1M parameter model with ~18–76 MB ONNX weights.
• High-speed CPU inference: ~200–350 ms per page (no GPU/CUDA required).
• Multilingual & Indic support: 80+ scripts including Malayalam, Marathi, Hindi, etc.
• Built-in layout analysis: Extracts reading order, bounding boxes, and Markdown.

Output contract
---------------
``OcrResult`` — per-document structured output containing:
    • ``markdown`` — full Markdown reconstruction of the document
    • ``blocks`` — list of ``TextBlock`` (text, bounding box, confidence, layout label)

The bounding boxes are preserved so the RAG layer can attach them as node
metadata for visual grounding and traceability.
"""

from __future__ import annotations

import json
import logging
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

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
    page_width: float = 0.0
    page_height: float = 0.0

    @classmethod
    def from_box(
        cls,
        box: list[float],
        page_width: float = 0.0,
        page_height: float = 0.0,
    ) -> "BoundingBox":
        """Convert an ``[x1, y1, x2, y2]`` box to this representation."""
        if len(box) >= 4:
            x1, y1, x2, y2 = box[:4]
            return cls(
                x=round(float(x1), 2),
                y=round(float(y1), 2),
                width=round(float(max(0.0, x2 - x1)), 2),
                height=round(float(max(0.0, y2 - y1)), 2),
                page_width=float(page_width),
                page_height=float(page_height),
            )
        return cls(x=0.0, y=0.0, width=0.0, height=0.0, page_width=float(page_width), page_height=float(page_height))

    # Backward compatibility alias
    from_surya = from_box

    def to_dict(self, normalized: bool = False) -> dict[str, float]:
        """
        Return dict representation.
        If normalized=True and page dimensions are known, return [0, 1] relative coordinates.
        Default normalized=False maintains backward compatibility for existing tests.
        """
        if normalized and self.page_width > 0 and self.page_height > 0:
            return {
                "x": round(self.x / self.page_width, 6),
                "y": round(self.y / self.page_height, 6),
                "width": round(self.width / self.page_width, 6),
                "height": round(self.height / self.page_height, 6),
            }
        return {"x": self.x, "y": self.y, "width": self.width, "height": self.height}

    def to_normalized_dict(self) -> dict[str, float]:
        """Always return [0, 1] coordinates if page dimensions are available."""
        if self.page_width > 0 and self.page_height > 0:
            return {
                "x": round(self.x / self.page_width, 6),
                "y": round(self.y / self.page_height, 6),
                "width": round(self.width / self.page_width, 6),
                "height": round(self.height / self.page_height, 6),
            }
        return self.to_dict(normalized=False)


@dataclass
class TextBlock:
    """A single recognised text segment with positional metadata."""

    text: str
    bbox: BoundingBox
    confidence: float
    block_type: str = "line"      # line | heading | table | list
    page: int = 0


@dataclass
class OcrResult:
    """Per-document OCR output."""

    source_path: str
    pages: list[list[TextBlock]] = field(default_factory=list)
    page_markdowns: list[str] = field(default_factory=list)
    page_dimensions: list[dict[str, float]] = field(default_factory=list)

    @property
    def markdown(self) -> str:
        """Render all pages to a single Markdown string."""
        if self.page_markdowns:
            parts: list[str] = []
            for page_idx, md in enumerate(self.page_markdowns):
                clean_md = md.strip()
                if clean_md:
                    parts.append(f"## Page {page_idx + 1}\n\n{clean_md}\n")
            if parts:
                return "\n".join(parts)

        # Fallback to block reconstruction
        parts = []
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


# ── Indra OCR Engine Wrapper ───────────────────────────────────────────────────

class IndraOcrEngine:
    """
    Lightweight CPU OCR engine powered by Datalab Indra OCR via ONNX Runtime.

    Parameters
    ----------
    threads : int
        Number of CPU threads for inference (default: 4).
    mode : str
        Indra pipeline mode (default: "ocr").
    """

    _converter: Any | None = None
    _ocr_lock: threading.Lock = threading.Lock()

    def __init__(self, threads: int = 4, mode: str = "ocr", **kwargs: Any) -> None:
        self.threads = threads
        self.mode = mode

    # ── Lazy model loading ─────────────────────────────────────────────────────

    def _load(self) -> Any:
        if IndraOcrEngine._converter is not None:
            return IndraOcrEngine._converter

        logger.info("Initializing Indra OCR engine (ONNX Runtime, threads=%d)...", self.threads)
        try:
            import indra_ocr
            IndraOcrEngine._converter = indra_ocr.load(threads=self.threads, mode=self.mode)
            logger.info("Indra OCR engine ready.")
        except ImportError as exc:
            raise RuntimeError(
                "indra-ocr is not installed. Run: pip install indra-ocr"
            ) from exc

        return IndraOcrEngine._converter

    # ── Public API ─────────────────────────────────────────────────────────────

    def run(self, file_paths: list[Path], job_id: str | None = None) -> list[OcrResult]:
        """
        Run OCR on a list of image or PDF files.
        Returns one ``OcrResult`` per input file.
        """
        if IndraOcrEngine._ocr_lock.locked():
            prog.stage(
                job_id,
                "queued",
                "Another OCR job is running — waiting in queue…",
            )
            logger.info("Job %s waiting for OCR lock…", job_id)

        with IndraOcrEngine._ocr_lock:
            prog.stage(job_id, "loading_models", "Loading Indra CPU OCR engine (ONNX)…")
            converter = self._load()
            prog.stage(job_id, "models_ready", "Indra OCR engine loaded ✓")

            results: list[OcrResult] = []
            for file_path in file_paths:
                prog.stage(
                    job_id,
                    "ocr_running",
                    f"Processing {file_path.name} via Indra CPU OCR…",
                )
                result = self._process_file(file_path, converter)
                results.append(result)

        total_lines = sum(len(r.flat_blocks()) for r in results)
        prog.stage(
            job_id,
            "ocr_complete",
            f"OCR complete — {total_lines} text line(s) extracted",
            lines=total_lines,
        )
        return results

    def run_single(self, file_path: Path, job_id: str | None = None) -> OcrResult:
        """Convenience wrapper for a single image or PDF file."""
        return self.run([file_path], job_id=job_id)[0]

    # ── Internal Document Processing ───────────────────────────────────────────

    def _process_file(self, file_path: Path, converter: Any) -> OcrResult:
        """Process an image or PDF file through Indra OCR converter."""
        str_path = str(file_path)
        pages_blocks: list[list[TextBlock]] = []
        page_markdowns: list[str] = []
        page_dimensions: list[dict[str, float]] = []

        try:
            pages_output = list(converter.convert(str_path))
        except Exception as exc:
            logger.exception("Indra OCR conversion failed for %s", str_path)
            raise

        is_pdf_file = file_path.suffix.lower() == ".pdf"
        pdf_doc = None
        if is_pdf_file:
            try:
                import pypdfium2 as pdfium
                pdf_doc = pdfium.PdfDocument(str_path)
            except Exception as e:
                logger.warning("Could not open PDF with pdfium for dimension check: %s", e)

        try:
            for page_idx, page in pages_output:
                # Determine page dimensions (backend OCR canvas resolution)
                page_w = float(getattr(page, "width", 0))
                page_h = float(getattr(page, "height", 0))

                if page_w <= 0 or page_h <= 0:
                    if pdf_doc is not None and page_idx < len(pdf_doc):
                        pdf_page = pdf_doc[page_idx]
                        pw_pt, ph_pt = pdf_page.get_size()
                        scale = converter.page_scale(pdf_page) if hasattr(converter, "page_scale") else (200.0 / 72.0)
                        page_w = float(round(pw_pt * scale))
                        page_h = float(round(ph_pt * scale))
                        rot = getattr(page, "rotation", 0)
                        if rot in (90, 270):
                            page_w, page_h = page_h, page_w
                    else:
                        # For images, read image dimensions
                        try:
                            import cv2
                            img = cv2.imread(str_path)
                            if img is not None:
                                page_h, page_w = float(img.shape[0]), float(img.shape[1])
                        except Exception:
                            pass

                if (page_w <= 0 or page_h <= 0) and hasattr(page, "lines") and page.lines:
                    page_w = float(max((getattr(l, "box", [0, 0, 0, 0])[2] for l in page.lines), default=0.0))
                    page_h = float(max((getattr(l, "box", [0, 0, 0, 0])[3] for l in page.lines), default=0.0))

                page_dimensions.append({"page": page_idx, "width": page_w, "height": page_h})

                # Save native page markdown
                if hasattr(page, "markdown") and page.markdown:
                    page_markdowns.append(page.markdown)

                # Map layout blocks to label lookup
                block_labels = {}
                if hasattr(page, "blocks") and page.blocks:
                    for b in page.blocks:
                        lbl = b.get("label", "line")
                        bbox = b.get("bbox", [])
                        if len(bbox) == 4:
                            block_labels[tuple(round(x, 1) for x in bbox)] = lbl

                # Build line blocks
                page_text_blocks: list[TextBlock] = []
                if hasattr(page, "lines") and page.lines:
                    for line in page.lines:
                        text = getattr(line, "text", "").strip()
                        if not text:
                            continue
                        box = getattr(line, "box", [0, 0, 0, 0])
                        conf = getattr(line, "conf", 1.0)
                        bbox = BoundingBox.from_box(box, page_width=page_w, page_height=page_h)
                        block_type = _classify_block(text)
                        page_text_blocks.append(
                            TextBlock(
                                text=text,
                                bbox=bbox,
                                confidence=conf,
                                block_type=block_type,
                                page=page_idx,
                            )
                        )

                pages_blocks.append(page_text_blocks)
                logger.info(
                    "Indra OCR: %s (page %d, %dx%d px) — %d lines extracted",
                    file_path.name,
                    page_idx + 1,
                    int(page_w),
                    int(page_h),
                    len(page_text_blocks),
                )
        finally:
            if pdf_doc is not None:
                try:
                    pdf_doc.close()
                except Exception:
                    pass

        return OcrResult(
            source_path=str_path,
            pages=pages_blocks,
            page_markdowns=page_markdowns,
            page_dimensions=page_dimensions,
        )


# ── Backward Compatibility Alias ───────────────────────────────────────────────
SuryaOcrEngine = IndraOcrEngine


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

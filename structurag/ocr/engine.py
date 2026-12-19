"""
Indra OCR Engine Wrapper
========================
Uses Datalab Indra OCR to digitize Indic and archival scans via CPU ONNX Runtime.
"""

from __future__ import annotations

import gc
import logging
import os
import threading
from pathlib import Path
from typing import Any

import structurag.progress as prog
from .models import BoundingBox, OcrResult, TextBlock
from .formatters import _classify_block, apply_layout_headings
from .tables import fold_table_regions

logger = logging.getLogger(__name__)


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

        lm_mode = os.getenv("OCR_LM_MODE", "all").strip().lower()
        dpi = float(os.getenv("OCR_DPI", "200.0"))
        logger.info(
            "Initializing Indra OCR engine (ONNX Runtime, threads=%d, dpi=%.0f, lm_mode=%s)...",
            self.threads,
            dpi,
            lm_mode,
        )
        try:
            import indra_ocr

            skip_lms: set[str] = set()
            if lm_mode == "none":
                skip_lms = {"lm.npz", "lm_world.npz", "lm_cjk.npz", "lm_rtl.npz"}
            elif lm_mode == "base":
                skip_lms = {"lm_world.npz", "lm_cjk.npz", "lm_rtl.npz"}

            if skip_lms:
                orig_exists = Path.exists

                def _patched_exists(self_path: Path) -> bool:
                    if self_path.name in skip_lms:
                        return False
                    return orig_exists(self_path)

                Path.exists = _patched_exists  # type: ignore[method-assign]
                try:
                    IndraOcrEngine._converter = indra_ocr.load(
                        threads=self.threads, dpi=dpi, mode=self.mode, math=False
                    )
                finally:
                    Path.exists = orig_exists  # type: ignore[method-assign]
            else:
                IndraOcrEngine._converter = indra_ocr.load(
                    threads=self.threads, dpi=dpi, mode=self.mode, math=False
                )
            gc.collect()
            logger.info("Indra OCR engine ready (lm_mode=%s).", lm_mode)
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
                gc.collect()

            if os.getenv("OCR_UNLOAD_AFTER_REQUEST", "0") == "1":
                IndraOcrEngine._converter = None
                converter = None
                gc.collect()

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

                # Use Indra's layout regions: section headers become headings, and
                # per-cell lines inside "Table" regions collapse into table blocks.
                layout_blocks = getattr(page, "blocks", None) or []
                page_text_blocks = apply_layout_headings(page_text_blocks, layout_blocks)
                page_text_blocks = fold_table_regions(page_text_blocks, layout_blocks, page_idx)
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


# Backward compatibility alias
SuryaOcrEngine = IndraOcrEngine

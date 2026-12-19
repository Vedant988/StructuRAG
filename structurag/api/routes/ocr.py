"""
OCR Routes
==========
Endpoints for document OCR extraction and standalone debug visualization.
"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Any

import aiofiles
from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse

from structurag.config import settings
from structurag.ocr import IndraOcrEngine, OcrResult, markdown_with_bboxes
from structurag.api.schemas import BlockItem, OcrResponse, PageDimension

logger = logging.getLogger(__name__)
router = APIRouter(tags=["ocr"])

SUPPORTED_MEDIA_TYPES = {
    "image/png",
    "image/jpeg",
    "image/webp",
    "image/tiff",
    "application/pdf",
}
SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".tiff", ".pdf"}


@router.post("/ocr", response_model=OcrResponse)
async def run_ocr(request: Request, file: UploadFile = File(...)) -> OcrResponse:
    """
    Upload a document image or PDF (PNG / JPG / WEBP / TIFF / PDF).
    Returns structured Markdown with bounding-box ``data-bbox`` spans
    and normalized [0, 1] coordinates.
    """
    file_ext = Path(file.filename or "").suffix.lower()
    if file.content_type not in SUPPORTED_MEDIA_TYPES and file_ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported media type: {file.content_type}. Upload an image (PNG, JPG, WEBP) or PDF.",
        )

    # Persist upload to disk
    suffix = file_ext or ".png"
    tmp_path = settings.upload_dir / f"{uuid.uuid4().hex}{suffix}"
    async with aiofiles.open(tmp_path, "wb") as f:
        content = await file.read()
        await f.write(content)

    try:
        ocr_engine: IndraOcrEngine = request.app.state.ocr_engine
        result: OcrResult = ocr_engine.run_single(tmp_path)
    except Exception as exc:
        logger.exception("OCR failed for %s", tmp_path)
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    # Tables are emitted as one "table" block followed by its "table-row" blocks,
    # whose ids match the <tr data-row-id> hooks inside the table's HTML.
    blocks_data: list[BlockItem] = []
    for b in result.flat_blocks():
        for item in (b, *b.rows):
            blocks_data.append(
                BlockItem(
                    id=item.block_id or f"b{len(blocks_data)}",
                    type=item.block_type,
                    text=item.text,
                    conf=round(float(item.confidence), 3),
                    bbox=item.bbox.to_normalized_dict(),
                    bbox_raw=item.bbox.to_dict(),
                    page=item.page,
                    html=item.html or None,
                )
            )

    page_dims = [
        PageDimension(
            page=int(d.get("page", idx)),
            width=float(d.get("width", 0)),
            height=float(d.get("height", 0)),
        )
        for idx, d in enumerate(getattr(result, "page_dimensions", []))
    ]

    return OcrResponse(
        source=str(tmp_path),
        pages=len(result.pages),
        markdown=result.markdown,
        markdown_with_grounding=markdown_with_bboxes(result),
        total_blocks=len(result.flat_blocks()),
        blocks=blocks_data,
        page_dimensions=page_dims,
    )


@router.post("/ocr/debug")
async def run_ocr_debug(file: UploadFile = File(...)) -> JSONResponse:
    """
    Runs the standalone OCR Debug Visualizer on the uploaded image.
    Returns the path to the timestamped debug folder containing images.
    """
    file_ext = Path(file.filename or "").suffix.lower()
    if file.content_type not in SUPPORTED_MEDIA_TYPES and file_ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported media type: {file.content_type}. Upload an image (PNG, JPG, WEBP) or PDF.",
        )

    suffix = file_ext or ".png"
    tmp_path = settings.upload_dir / f"{uuid.uuid4().hex}{suffix}"
    async with aiofiles.open(tmp_path, "wb") as f:
        content = await file.read()
        await f.write(content)

    try:
        import sys
        debug_script_dir = Path(__file__).parent.parent.parent.parent / "debug_ocr"
        if str(debug_script_dir) not in sys.path:
            sys.path.insert(0, str(debug_script_dir))
        from visualize_pipeline import run_debug_pipeline

        debug_out_dir = run_debug_pipeline(tmp_path)
        folder_name = debug_out_dir.name
        
        image_files = [f.name for f in debug_out_dir.glob("*.png")]

        return JSONResponse(
            content={
                "status": "success",
                "debug_folder": folder_name,
                "debug_url_prefix": f"/debug_outputs/{folder_name}/",
                "images": image_files,
            }
        )
    except Exception as exc:
        logger.exception("OCR Debug visualization failed for %s", tmp_path)
        raise HTTPException(status_code=500, detail=str(exc)) from exc

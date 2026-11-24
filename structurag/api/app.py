"""
FastAPI Application
===================
Exposes three groups of endpoints:

/ocr      — Upload image(s), run Surya OCR, return Markdown + bounding boxes
/ingest   — Ingest an OCR result (or raw Markdown) into the Pinecone RAG index
/query    — Submit a natural-language question, get an LLM answer + grounding

Application lifespan
--------------------
The Surya OCR models and LlamaIndex embedding model are both expensive to
load.  They are initialised once in the ``lifespan`` async context manager
and stored in ``app.state`` for reuse across requests.
"""

from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator

import aiofiles
import asyncio
import json
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from structurag.config import settings
from structurag.ocr import IndraOcrEngine, OcrResult, SuryaOcrEngine, markdown_with_bboxes
from structurag.rag import IngestionPipeline, QueryResponse, RetrievalEngine
import structurag.progress as prog

logger = logging.getLogger(__name__)

SUPPORTED_MEDIA_TYPES = {
    "image/png",
    "image/jpeg",
    "image/webp",
    "image/tiff",
    "application/pdf",
}
SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".tiff", ".pdf"}


# ── Lifespan (shared state) ────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialise expensive resources once; clean up on shutdown."""
    logger.info("StructuRAG starting up…")

    # Register the running event loop so progress.emit_sync() works from threads
    prog.set_main_loop(asyncio.get_running_loop())

    app.state.ocr_engine = IndraOcrEngine(threads=settings.ocr_threads)
    app.state.ingest_pipeline = IngestionPipeline()
    # RetrievalEngine shares the same docstore as the ingestion pipeline
    app.state.retrieval_engine = RetrievalEngine(
        docstore=app.state.ingest_pipeline._docstore,
    )

    logger.info("StructuRAG ready.")
    yield
    logger.info("StructuRAG shutting down.")


# ── App factory ────────────────────────────────────────────────────────────────

def create_app() -> FastAPI:
    app = FastAPI(
        title="StructuRAG API",
        description=(
            "Archival Indic Retrieval System — "
            "OCR + Hierarchical RAG for Malayalam documents"
        ),
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    _register_routes(app)

    # Serve the frontend SPA at /app (static HTML/CSS/JS)
    _frontend_dir = Path(__file__).parent.parent.parent / "frontend"
    if _frontend_dir.exists():
        app.mount("/app", StaticFiles(directory=str(_frontend_dir), html=True), name="frontend")
        logger.info("Frontend served at /app from %s", _frontend_dir)
        
    # Serve debug outputs for the UI
    _debug_dir = Path(__file__).parent.parent.parent / "debug_ocr" / "output"
    _debug_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/debug_outputs", StaticFiles(directory=str(_debug_dir)), name="debug_outputs")

    return app


# ── Pydantic schemas ───────────────────────────────────────────────────────────

class BlockItem(BaseModel):
    id: str
    type: str = "line"
    text: str = ""
    conf: float = 1.0
    bbox: dict[str, float]
    bbox_raw: dict[str, float] | None = None
    page: int = 0


class PageDimension(BaseModel):
    page: int
    width: float
    height: float


class OcrResponse(BaseModel):
    """Response from the /ocr endpoint."""

    source: str
    pages: int
    markdown: str
    markdown_with_grounding: str
    total_blocks: int
    blocks: list[BlockItem] = []
    page_dimensions: list[PageDimension] = []


class IngestRequest(BaseModel):
    """Request body for /ingest/markdown."""

    markdown: str
    source_label: str = "manual_upload"


class IngestResponse(BaseModel):
    source: str
    nodes_total: int
    nodes_leaf: int


class QueryRequest(BaseModel):
    question: str
    top_k: int = 12
    mmr_threshold: float = 0.7


class QueryResponseSchema(BaseModel):
    answer: str
    query: str
    model: str
    source_nodes: list[dict[str, Any]]


# ── Route registration ─────────────────────────────────────────────────────────

def _register_routes(app: FastAPI) -> None:

    # ── Health ──────────────────────────────────────────────────────────────────

    @app.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status": "ok", "version": "0.1.0"}

    @app.get("/", include_in_schema=False)
    async def root_redirect() -> RedirectResponse:
        """Redirect root to the frontend SPA."""
        return RedirectResponse(url="/app/")

    # ── Progress / SSE ───────────────────────────────────────────────────────────

    @app.get("/progress/{job_id}", tags=["ingest"])
    async def get_progress(job_id: str) -> StreamingResponse:
        """
        Server-Sent Events stream for a running ingest job.
        The client opens an ``EventSource`` on this URL and receives JSON
        events as each pipeline stage completes.
        """
        async def event_gen():
            try:
                async for event in prog.stream(job_id):
                    yield f"data: {json.dumps(event)}\n\n"
                    # Heartbeat comment every iteration keeps proxies alive
                    yield ": heartbeat\n\n"
            except (asyncio.CancelledError, GeneratorExit):
                # Browser disconnected — worker thread keeps running fine
                logger.debug("SSE client disconnected for job %s", job_id)

        return StreamingResponse(
            event_gen(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
                "Connection": "keep-alive",
            },
        )

    # ── OCR ─────────────────────────────────────────────────────────────────────

    @app.post("/ocr", response_model=OcrResponse, tags=["ocr"])
    async def run_ocr(file: UploadFile = File(...)) -> OcrResponse:
        """
        Upload a document image or PDF (PNG / JPG / WEBP / TIFF / PDF).

        Returns structured Markdown with bounding-box ``data-bbox`` spans
        for each recognised text block.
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
            ocr_engine: IndraOcrEngine = app.state.ocr_engine
            result: OcrResult = ocr_engine.run_single(tmp_path)
        except Exception as exc:
            logger.exception("OCR failed for %s", tmp_path)
            raise HTTPException(status_code=500, detail=str(exc)) from exc

        blocks_data = [
            BlockItem(
                id=f"b{i}",
                type=b.block_type,
                text=b.text,
                conf=round(float(b.confidence), 3),
                bbox=b.bbox.to_normalized_dict(),
                bbox_raw=b.bbox.to_dict(),
                page=b.page,
            )
            for i, b in enumerate(result.flat_blocks())
        ]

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

    # ── OCR Debug ───────────────────────────────────────────────────────────────

    @app.post("/ocr/debug", tags=["ocr"])
    async def run_ocr_debug(file: UploadFile = File(...)):
        """
        Runs the standalone OCR Debug Visualizer on the uploaded image.
        Returns the path to the timestamped debug folder containing images.
        """
        suffix = Path(file.filename or "upload").suffix or ".png"
        tmp_path = settings.upload_dir / f"{uuid.uuid4().hex}{suffix}"
        async with aiofiles.open(tmp_path, "wb") as f:
            await f.write(await file.read())
            
        import sys
        sys.path.append(str(Path(__file__).parent.parent.parent))
        from debug_ocr.visualize_pipeline import run as run_visualizer
        
        loop = asyncio.get_running_loop()
        def _run():
            run_visualizer(str(tmp_path), device=settings.ocr_device)
            # Find the newest folder in debug_ocr/output containing this stem
            out_dir = Path(__file__).parent.parent.parent / "debug_ocr" / "output"
            folders = [f for f in out_dir.iterdir() if f.is_dir() and tmp_path.stem in f.name]
            if not folders:
                return None
            folders.sort(key=lambda x: x.stat().st_mtime, reverse=True)
            return folders[0].name

        try:
            folder_name = await loop.run_in_executor(None, _run)
            if folder_name:
                return {"status": "success", "folder_url": f"/debug_outputs/{folder_name}"}
            raise HTTPException(status_code=500, detail="Debug folder not generated")
        except Exception as exc:
            logger.exception("OCR Debug failed for %s", tmp_path)
            raise HTTPException(status_code=500, detail=str(exc)) from exc


    # ── Ingest — from file ──────────────────────────────────────────────────────

    @app.post("/ingest/file", tags=["ingest"])
    async def ingest_file(file: UploadFile = File(...)):
        """
        Upload a document image or PDF, run Indra OCR, and ingest into Pinecone.

        Returns ``{job_id}`` immediately. The caller should open
        ``GET /progress/{job_id}`` as a Server-Sent Event stream to receive
        real-time stage updates and the final completion payload.
        """
        file_ext = Path(file.filename or "").suffix.lower()
        if file.content_type not in SUPPORTED_MEDIA_TYPES and file_ext not in SUPPORTED_EXTENSIONS:
            raise HTTPException(status_code=415, detail="Unsupported document type (upload PNG, JPG, WEBP, or PDF)")

        suffix = file_ext or ".png"
        tmp_path = settings.upload_dir / f"{uuid.uuid4().hex}{suffix}"
        async with aiofiles.open(tmp_path, "wb") as f:
            await f.write(await file.read())

        # Create a progress job queue
        job_id = prog.new_job()

        # Run the blocking OCR + ingest in the thread pool
        loop = asyncio.get_running_loop()
        ocr_engine = app.state.ocr_engine
        pipeline = app.state.ingest_pipeline

        def _worker():
            try:
                result: OcrResult = ocr_engine.run_single(tmp_path, job_id=job_id)
                pipeline.ingest(result, job_id=job_id)
            except Exception as exc:
                logger.exception("Ingest-file job %s failed", job_id)
                prog.error(job_id, str(exc))

        loop.run_in_executor(None, _worker)
        return {"job_id": job_id}

    # ── Ingest — from Markdown ──────────────────────────────────────────────────

    @app.post("/ingest/markdown", response_model=IngestResponse, tags=["ingest"])
    async def ingest_markdown(body: IngestRequest) -> IngestResponse:
        """
        Ingest pre-existing Markdown text directly into the RAG index
        (useful for previously OCR'd or manually transcribed documents).
        """
        try:
            pipeline: IngestionPipeline = app.state.ingest_pipeline
            stats = pipeline.ingest_markdown(body.markdown, body.source_label)
        except Exception as exc:
            logger.exception("Ingest-markdown failed")
            raise HTTPException(status_code=500, detail=str(exc)) from exc

        return IngestResponse(
            source=stats["source"],
            nodes_total=stats["nodes_total"],
            nodes_leaf=stats["nodes_leaf"],
        )

    # ── Query ───────────────────────────────────────────────────────────────────

    @app.post("/query", response_model=QueryResponseSchema, tags=["query"])
    async def query(body: QueryRequest) -> QueryResponseSchema:
        """
        Submit a natural-language question.

        Returns:
        • ``answer``       — LLM-generated answer grounded in archival text
        • ``source_nodes`` — retrieved passages with scores and bounding boxes
        """
        try:
            engine: RetrievalEngine = app.state.retrieval_engine
            response: QueryResponse = engine.query(body.question)
        except Exception as exc:
            logger.exception("Query failed")
            raise HTTPException(status_code=500, detail=str(exc)) from exc

        return QueryResponseSchema(**response.to_dict())

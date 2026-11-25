"""
FastAPI Application Factory
===========================
Configures the FastAPI application, mounts sub-routers, serves static assets,
and sets up application lifespan.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from structurag.config import settings
from structurag.ocr import IndraOcrEngine
import structurag.progress as prog
from structurag.api.routes import system_router, ocr_router, rag_router
from structurag.api.schemas import (
    BlockItem,
    IngestRequest,
    IngestResponse,
    OcrResponse,
    PageDimension,
    QueryRequest,
    QueryResponseSchema,
)

logger = logging.getLogger(__name__)


# ── Lifespan (shared state) ────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialise expensive resources once; clean up on shutdown."""
    logger.info("StructuRAG starting up…")

    # Register the running event loop so progress.emit_sync() works from threads
    try:
        prog.set_main_loop(asyncio.get_running_loop())
    except Exception:
        pass

    # Only initialize engines if not already provided (e.g. mocked by tests)
    if not hasattr(app.state, "ocr_engine") or app.state.ocr_engine is None:
        app.state.ocr_engine = IndraOcrEngine(threads=settings.ocr_threads)
    if not hasattr(app.state, "ingest_pipeline") or app.state.ingest_pipeline is None:
        try:
            from structurag.rag.ingestion import IngestionPipeline
            app.state.ingest_pipeline = IngestionPipeline()
        except Exception as e:
            logger.warning("Ingest pipeline init skipped (offline or test environment): %s", e)
    if not hasattr(app.state, "retrieval_engine") or app.state.retrieval_engine is None:
        try:
            from structurag.rag.retrieval import RetrievalEngine
            docstore = getattr(app.state.ingest_pipeline, "_docstore", None)
            app.state.retrieval_engine = RetrievalEngine(docstore=docstore)
        except Exception as e:
            logger.warning("Retrieval engine init skipped (offline or test environment): %s", e)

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

    # Register modular route collections
    app.include_router(system_router)
    app.include_router(ocr_router)
    app.include_router(rag_router)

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


__all__ = [
    "create_app",
    "lifespan",
    "BlockItem",
    "PageDimension",
    "OcrResponse",
    "IngestRequest",
    "IngestResponse",
    "QueryRequest",
    "QueryResponseSchema",
]

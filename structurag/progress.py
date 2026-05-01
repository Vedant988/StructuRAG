"""
Real-time Progress Events
=========================
Thread-safe async queue per-job.  The OCR / Ingest pipeline calls
``emit_sync()`` from a worker thread; the FastAPI SSE endpoint reads
from the queue and streams JSON events to the browser.

Event shape
-----------
Every event is a plain dict serialised as JSON in the SSE ``data`` field::

    {"type": "stage",    "stage": "loading_models", "label": "Loading Surya OCR models…"}
    {"type": "stage",    "stage": "models_ready",   "label": "Models loaded ✓", "elapsed": 1.2}
    {"type": "stage",    "stage": "ocr_running",    "label": "Running detection + recognition…"}
    {"type": "stage",    "stage": "ocr_complete",   "label": "OCR complete", "lines": 42}
    {"type": "stage",    "stage": "building",       "label": "Building node hierarchy…"}
    {"type": "stage",    "stage": "embedding",      "label": "Embedding & upserting to Pinecone…"}
    {"type": "complete", "nodes_total": 12, "nodes_leaf": 4, "source": "…", "markdown": "…",
     "blocks": [...]}
    {"type": "error",    "message": "…"}
"""

from __future__ import annotations

import asyncio
import time
import uuid
from typing import Any, AsyncGenerator

# ── Global store ───────────────────────────────────────────────────────────────

_queues: dict[str, asyncio.Queue] = {}
_main_loop: asyncio.AbstractEventLoop | None = None


def set_main_loop(loop: asyncio.AbstractEventLoop) -> None:
    """Called once during FastAPI startup to register the event loop."""
    global _main_loop
    _main_loop = loop


# ── Job lifecycle ──────────────────────────────────────────────────────────────

def new_job() -> str:
    """Create a new job queue and return its ID."""
    jid = uuid.uuid4().hex
    _queues[jid] = asyncio.Queue(maxsize=200)
    return jid


def emit_sync(jid: str, event: dict[str, Any]) -> None:
    """
    Thread-safe emit from synchronous OCR/ingest worker threads.
    Uses ``call_soon_threadsafe`` to ferry the event into the main event loop.
    """
    if not jid or jid not in _queues:
        return
    if _main_loop and _main_loop.is_running():
        try:
            _main_loop.call_soon_threadsafe(_queues[jid].put_nowait, event)
        except Exception:
            pass


async def emit(jid: str, event: dict[str, Any]) -> None:
    """Async emit — for use inside coroutines."""
    if jid and jid in _queues:
        await _queues[jid].put(event)


async def stream(jid: str) -> AsyncGenerator[dict, None]:
    """
    Async generator — yields events until ``complete`` or ``error``.
    Timeout is 30 minutes (1800 s) — enough for the slowest CPU OCR jobs.
    If the queue times out, emits an error event so the browser knows.
    """
    q = _queues.get(jid)
    if q is None:
        return
    try:
        while True:
            try:
                event = await asyncio.wait_for(q.get(), timeout=1800.0)  # 30 min
            except asyncio.TimeoutError:
                # Worker took too long — tell the browser and bail out
                yield {"type": "error", "message": "Processing timed out after 30 minutes. The job may still be running server-side — check the terminal."}
                break
            yield event
            if event.get("type") in ("complete", "error"):
                break
    finally:
        _queues.pop(jid, None)


# ── Convenience helpers ────────────────────────────────────────────────────────

def stage(jid: str, stage_id: str, label: str, **extra: Any) -> None:
    """Emit a stage-change event from a sync thread."""
    emit_sync(jid, {"type": "stage", "stage": stage_id, "label": label, **extra})


def complete(jid: str, **payload: Any) -> None:
    """Emit the final completion event from a sync thread."""
    emit_sync(jid, {"type": "complete", **payload})


def error(jid: str, message: str) -> None:
    """Emit an error event from a sync thread."""
    emit_sync(jid, {"type": "error", "message": message})

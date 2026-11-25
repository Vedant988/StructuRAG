"""
System Routes
=============
Health checks, root redirect, and Server-Sent Events (SSE) progress streaming.
"""

from __future__ import annotations

import asyncio
import json
import logging
from fastapi import APIRouter
from fastapi.responses import RedirectResponse, StreamingResponse

import structurag.progress as prog

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    """Health check endpoint for Render / container probes."""
    return {"status": "ok", "version": "0.1.0"}


@router.get("/", include_in_schema=False)
async def root_redirect() -> RedirectResponse:
    """Redirect root to the frontend SPA."""
    return RedirectResponse(url="/app/")


@router.get("/progress/{job_id}", tags=["ingest"])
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

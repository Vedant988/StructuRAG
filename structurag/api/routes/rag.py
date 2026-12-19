"""
RAG Routes
==========
Query synthesis and Markdown ingestion endpoints.
"""

from __future__ import annotations

import logging
from fastapi import APIRouter, HTTPException, Request

from structurag.api.schemas import (
    IngestRequest,
    IngestResponse,
    QueryRequest,
    QueryResponseSchema,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["rag"])


@router.post("/query", response_model=QueryResponseSchema)
async def query_endpoint(request: Request, body: QueryRequest) -> QueryResponseSchema:
    """
    Ask a question over the ingested archival corpus.
    Uses LlamaIndex RetrievalEngine + Groq LLM + Pinecone Inference vectors.
    """
    try:
        from structurag.api.app import get_retrieval_engine
        engine = get_retrieval_engine(request.app)
        resp = engine.query(
            question=body.question,
            top_k=body.top_k,
            mmr_threshold=body.mmr_threshold,
        )
    except Exception as exc:
        logger.exception("Query failed: %s", body.question)
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return QueryResponseSchema(
        answer=resp.answer,
        query=resp.query,
        model=resp.model,
        source_nodes=[
            {
                "node_id": n.node_id,
                "text": n.text,
                "score": n.score,
                "source": n.source,
                "page": n.page,
                "bbox_blocks": [b.to_dict() for b in n.bbox_blocks],
            }
            for n in resp.source_nodes
        ],
    )


@router.post("/ingest/markdown", response_model=IngestResponse)
async def ingest_markdown(request: Request, body: IngestRequest) -> IngestResponse:
    """Ingest a raw Markdown string into the vector store without running OCR."""
    try:
        from structurag.api.app import get_ingest_pipeline
        pipeline = get_ingest_pipeline(request.app)
        stats = pipeline.ingest_markdown(body.markdown, source_label=body.source_label)
    except Exception as exc:
        logger.exception("Markdown ingestion failed for label: %s", body.source_label)
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return IngestResponse(
        source=stats["source"],
        nodes_total=stats["nodes_total"],
        nodes_leaf=stats["nodes_leaf"],
    )

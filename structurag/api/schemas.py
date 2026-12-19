"""
API Data Schemas
================
Pydantic schemas for StructuRAG HTTP request and response contracts.
"""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel


class BlockItem(BaseModel):
    id: str
    type: str = "line"
    text: str = ""
    conf: float = 1.0
    bbox: dict[str, float]
    bbox_raw: dict[str, float] | None = None
    page: int = 0
    html: str | None = None  # table blocks: <table> with tr[data-row-id] row hooks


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

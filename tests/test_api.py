"""
Tests — FastAPI Endpoints
=========================
Integration-level tests using the HTTPX async test client.
Heavy dependencies (Surya, Pinecone, GroqCloud) are mocked.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient, ASGITransport

from structurag.api.app import create_app
from structurag.ocr.pipeline import BoundingBox, OcrResult, TextBlock
from structurag.rag.retrieval import QueryResponse, SourceNode


@pytest.fixture
def app():
    """Create a fresh app instance with mocked state."""
    application = create_app()
    # Provide mock state so lifespan isn't required for unit tests
    mock_ocr = MagicMock()
    mock_ingest = MagicMock()
    mock_retrieval = MagicMock()

    bbox = BoundingBox(x=0, y=0, width=100, height=20)
    fake_result = OcrResult(
        source_path="/tmp/test.png",
        pages=[[TextBlock(text="Kerala land record", bbox=bbox, confidence=0.9)]],
    )
    mock_ocr.run_single.return_value = fake_result
    mock_ingest.ingest.return_value = {
        "source": "/tmp/test.png",
        "documents": 1,
        "nodes_total": 5,
        "nodes_leaf": 4,
    }
    mock_retrieval.query.return_value = QueryResponse(
        answer="The land belongs to the Nair family.",
        source_nodes=[
            SourceNode(
                node_id="abc123",
                text="Kerala land record",
                score=0.95,
                source="/tmp/test.png",
                page=0,
                bbox_blocks=[],
            )
        ],
        query="Who owns the land?",
        model="llama3-70b-8192",
    )

    application.state.ocr_engine = mock_ocr
    application.state.ingest_pipeline = mock_ingest
    application.state.retrieval_engine = mock_retrieval
    return application


@pytest.mark.asyncio
async def test_health(app) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_query_endpoint(app) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/query",
            json={"question": "Who owns the land?"},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert "answer" in data
    assert data["answer"] == "The land belongs to the Nair family."
    assert len(data["source_nodes"]) == 1
    assert data["source_nodes"][0]["score"] == pytest.approx(0.95)


@pytest.mark.asyncio
async def test_ingest_markdown(app) -> None:
    app.state.ingest_pipeline.ingest_markdown.return_value = {
        "source": "test_doc",
        "nodes_total": 10,
        "nodes_leaf": 8,
    }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/ingest/markdown",
            json={"markdown": "## Section 1\n\nThis is a test.", "source_label": "test_doc"},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["nodes_total"] == 10

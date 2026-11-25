"""RAG sub-package."""

from typing import TYPE_CHECKING
from structurag.rag.models import QueryResponse, SourceNode

if TYPE_CHECKING:
    from structurag.rag.ingestion import IngestionPipeline
    from structurag.rag.retrieval import RetrievalEngine

__all__ = [
    "IngestionPipeline",
    "QueryResponse",
    "RetrievalEngine",
    "SourceNode",
]


def __getattr__(name: str):
    if name == "IngestionPipeline":
        from structurag.rag.ingestion import IngestionPipeline
        return IngestionPipeline
    if name == "RetrievalEngine":
        from structurag.rag.retrieval import RetrievalEngine
        return RetrievalEngine
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


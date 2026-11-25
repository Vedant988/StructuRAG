"""
RAG Data Models
===============
Pure data classes representing retrieved source nodes and synthesized query responses.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SourceNode:
    """A single retrieved source node contributed to the answer."""

    node_id: str
    text: str
    score: float
    source: str
    page: int
    bbox_blocks: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class QueryResponse:
    """Full retrieval + generation response."""

    answer: str
    source_nodes: list[SourceNode]
    query: str
    model: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "answer": self.answer,
            "query": self.query,
            "model": self.model,
            "source_nodes": [
                {
                    "node_id": n.node_id,
                    "text": n.text,
                    "score": n.score,
                    "source": n.source,
                    "page": n.page,
                    "grounding": n.bbox_blocks,
                }
                for n in self.source_nodes
            ],
        }

"""
Pinecone Inference Embedding
============================
Wraps Pinecone's Inference API (``pc.inference.embed``) as a LlamaIndex
``BaseEmbedding`` so it drops into the LlamaIndex pipeline with zero friction.

Why a custom class?
-------------------
``llama-text-embed-v2`` is a *server-side* model hosted by Pinecone.
Unlike HuggingFace models, you do not download weights locally — Pinecone
runs the model on their infrastructure and returns float vectors.

The Pinecone client call::

    pc.inference.embed(
        model="llama-text-embed-v2",
        inputs=["text1", "text2"],
        parameters={
            "input_type": "passage",   # "passage" for docs, "query" for questions
            "truncate": "END",
            "dimension": 1024,         # ← correct key (NOT output_dimensionality)
        },
    )

Dimensionality
--------------
``llama-text-embed-v2``'s native dim is 4096. Pinecone supports
``dimension`` truncation to 1024 (Matryoshka dimensions).
This matches the Pinecone index dimension set in .env.
"""

from __future__ import annotations

import logging
from typing import Any

from llama_index.core.base.embeddings.base import BaseEmbedding
from pinecone import Pinecone

logger = logging.getLogger(__name__)


class PineconeInferenceEmbedding(BaseEmbedding):
    """
    LlamaIndex embedding adapter for Pinecone's hosted inference API.

    Parameters
    ----------
    api_key:        Pinecone API key.
    model:          Pinecone inference model name (e.g. ``"llama-text-embed-v2"``).
    output_dim:     Desired output dimensionality (must match your index!).
    """

    # Pydantic fields — BaseEmbedding is a pydantic model
    _pc: Any = None          # Pinecone client (not a pydantic field)
    model: str = "llama-text-embed-v2"
    output_dim: int = 1024

    class Config:
        arbitrary_types_allowed = True

    def __init__(self, api_key: str, model: str = "llama-text-embed-v2", output_dim: int = 1024, **kwargs: Any) -> None:
        super().__init__(model_name=model, **kwargs)
        object.__setattr__(self, "model", model)
        object.__setattr__(self, "output_dim", output_dim)
        object.__setattr__(self, "_pc", Pinecone(api_key=api_key))
        logger.info(
            "PineconeInferenceEmbedding ready — model: %s | dim: %d",
            model,
            output_dim,
        )

    # ── Core embed calls ───────────────────────────────────────────────────────

    def _embed(self, texts: list[str], input_type: str) -> list[list[float]]:
        """Call Pinecone Inference API and return raw float vectors."""
        pc: Pinecone = object.__getattribute__(self, "_pc")
        model: str = object.__getattribute__(self, "model")
        output_dim: int = object.__getattribute__(self, "output_dim")

        result = pc.inference.embed(
            model=model,
            inputs=texts,
            parameters={
                "input_type": input_type,
                "truncate": "END",
                "dimension": output_dim,   # Pinecone API uses 'dimension', not 'output_dimensionality'
            },
        )
        # result.data is a list of EmbeddingData objects with a .values attribute
        return [item.values for item in result.data]

    # ── LlamaIndex BaseEmbedding interface ─────────────────────────────────────

    def _get_query_embedding(self, query: str) -> list[float]:
        """Single query embedding (input_type='query' for retrieval quality)."""
        return self._embed([query], input_type="query")[0]

    def _get_text_embedding(self, text: str) -> list[float]:
        """Single document/passage embedding."""
        return self._embed([text], input_type="passage")[0]

    def _get_text_embeddings(self, texts: list[str]) -> list[list[float]]:
        """Batch document embeddings — more efficient than calling one by one."""
        return self._embed(texts, input_type="passage")

    async def _aget_query_embedding(self, query: str) -> list[float]:
        """Async query embedding (delegates to sync — Pinecone SDK is sync-only)."""
        return self._get_query_embedding(query)

    async def _aget_text_embedding(self, text: str) -> list[float]:
        return self._get_text_embedding(text)

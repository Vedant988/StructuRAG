"""
Retrieval Pipeline
==================
Auto-Merging Retriever with Maximal Marginal Relevance (MMR)
------------------------------------------------------------

Retrieval strategy
~~~~~~~~~~~~~~~~~~
1. **Vector search** — retrieve the top-k *leaf* nodes from Pinecone using
   cosine-similarity over the BGE-small-en embeddings.
2. **Auto-merging** — for each retrieved leaf node, check whether enough
   sibling nodes have been retrieved to justify returning the *parent* node
   instead.  This recovers full legal clauses / paragraphs even when only
   fragments were retrieved.
3. **MMR re-ranking** — apply Maximal Marginal Relevance to the merged node
   set to balance relevance and diversity, suppressing near-duplicate content.
4. **Response synthesis** — the final context is sent to the GroqCloud LLM
   (Llama-3 70B / Mixtral) with a prompt tuned for Malayalam archival law.

The returned ``QueryResponse`` includes:
• ``answer``        — LLM-generated answer
• ``source_nodes``  — list of contributing nodes with text snippets
• ``grounding``     — bounding-box metadata for frontend highlighting
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from llama_index.core import StorageContext, VectorStoreIndex
from llama_index.core.indices.postprocessor import (
    MetadataReplacementPostProcessor,
    SentenceTransformerRerank,
)
from llama_index.core.postprocessor.llm_rerank import LLMRerank
from llama_index.core.retrievers import AutoMergingRetriever
from llama_index.core.query_engine import RetrieverQueryEngine
from llama_index.core.response_synthesizers import get_response_synthesizer
from llama_index.core.storage.docstore import SimpleDocumentStore

from structurag.rag.ingestion import configure_llamaindex, get_pinecone_store

logger = logging.getLogger(__name__)


# ── Response model ─────────────────────────────────────────────────────────────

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


# ── System prompt ──────────────────────────────────────────────────────────────

_SYSTEM_PROMPT = """\
You are an expert legal archivist specialising in historical Malayalam documents,
land records, and colonial-era administrative texts from Kerala.
Answer the user's question using ONLY the provided context from OCR-digitised
archival documents.  Where relevant, cite the page number or section header.
If the answer is not contained in the context, say so clearly.
Do NOT fabricate legal clauses or dates.
"""


# ── Retrieval engine ───────────────────────────────────────────────────────────

class RetrievalEngine:
    """
    Wraps LlamaIndex's ``AutoMergingRetriever`` + MMR post-processor.

    Parameters
    ----------
    similarity_top_k:
        Number of leaf nodes to fetch from Pinecone before auto-merging.
    mmr_threshold:
        MMR diversity threshold in [0, 1].  Higher → more diverse results.
    """

    def __init__(
        self,
        docstore: SimpleDocumentStore,
        similarity_top_k: int = 12,
        mmr_threshold: float = 0.7,
    ) -> None:
        configure_llamaindex()

        self._docstore = docstore
        self._similarity_top_k = similarity_top_k
        self._mmr_threshold = mmr_threshold

        vector_store = get_pinecone_store()
        storage_ctx = StorageContext.from_defaults(
            vector_store=vector_store,
            docstore=self._docstore,
        )

        # Reconstruct the index from the existing Pinecone namespace
        self._index = VectorStoreIndex.from_vector_store(
            vector_store=vector_store,
            storage_context=storage_ctx,
        )

        self._query_engine = self._build_query_engine()
        logger.info("RetrievalEngine initialised.")

    # ── Builder ────────────────────────────────────────────────────────────────

    def _build_query_engine(self) -> RetrieverQueryEngine:
        """
        Compose the full retrieval + post-processing + synthesis pipeline.

        Pipeline stages
        ~~~~~~~~~~~~~~~
        1. ``VectorIndexRetriever``  — cosine ANN over Pinecone embeddings
        2. ``AutoMergingRetriever``  — promotes leaves → parent when ≥ 50 %
                                        siblings are retrieved
        3. ``MetadataReplacementPostProcessor`` — swap sentence-window nodes
                                                   for full parent text
        4. MMR via ``VectorIndexRetriever(vector_store_query_mode="mmr")``
        5. ``get_response_synthesizer`` with GroqCloud LLM
        """
        from llama_index.core.retrievers import VectorIndexRetriever
        from llama_index.core.vector_stores.types import VectorStoreQueryMode

        # Base retriever — vector similarity
        base_retriever = VectorIndexRetriever(
            index=self._index,
            similarity_top_k=self._similarity_top_k,
            vector_store_query_mode=VectorStoreQueryMode.MMR,
            vector_store_kwargs={"mmr_threshold": self._mmr_threshold},
        )

        # Auto-merging wraps the base retriever
        auto_merge_retriever = AutoMergingRetriever(
            vector_retriever=base_retriever,
            storage_context=StorageContext.from_defaults(
                vector_store=get_pinecone_store(),
                docstore=self._docstore,
            ),
            simple_ratio_thresh=0.5,   # merge if ≥ 50 % of siblings retrieved
            verbose=False,
        )

        # Response synthesizer with custom system prompt
        synthesizer = get_response_synthesizer(
            response_mode="compact",
            verbose=False,
        )

        return RetrieverQueryEngine(
            retriever=auto_merge_retriever,
            response_synthesizer=synthesizer,
            node_postprocessors=[
                MetadataReplacementPostProcessor(target_metadata_key="window"),
            ],
        )

    # ── Public API ─────────────────────────────────────────────────────────────

    def query(self, question: str) -> QueryResponse:
        """
        Execute the full RAG pipeline for a user question.

        Returns a ``QueryResponse`` with answer text, source nodes, and
        bounding-box grounding metadata.
        """
        import json
        from structurag.config import settings

        logger.info("Query: %s", question)
        response = self._query_engine.query(question)

        source_nodes: list[SourceNode] = []
        for node_with_score in response.source_nodes:
            node = node_with_score.node
            meta = node.metadata or {}
            try:
                bbox_blocks = json.loads(meta.get("blocks", "[]"))
            except (json.JSONDecodeError, TypeError):
                bbox_blocks = []

            source_nodes.append(
                SourceNode(
                    node_id=node.node_id,
                    text=node.get_content(),
                    score=node_with_score.score or 0.0,
                    source=meta.get("source", "unknown"),
                    page=int(meta.get("page", -1)),
                    bbox_blocks=bbox_blocks,
                )
            )

        return QueryResponse(
            answer=str(response),
            source_nodes=source_nodes,
            query=question,
            model=settings.groq_model,
        )

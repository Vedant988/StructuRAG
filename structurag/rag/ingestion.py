"""
RAG Ingestion Pipeline
======================
Ingests OCR results into Pinecone using flat recursive chunking.

Splitting strategy
------------------
SentenceSplitter: chunk_size=1000 chars, overlap=400 chars.
Simple, generic, and robust for archival / scanned documents.
All chunks are embedded and upserted into Pinecone directly.
"""


from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from llama_index.core import Document, Settings as LISettings, StorageContext, VectorStoreIndex
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.schema import BaseNode
from llama_index.core.storage.docstore import SimpleDocumentStore
from llama_index.llms.groq import Groq
from llama_index.vector_stores.pinecone import PineconeVectorStore
from pinecone import Pinecone, ServerlessSpec

from structurag.config import settings
from structurag.embeddings import PineconeInferenceEmbedding
from structurag.ocr.pipeline import OcrResult
import structurag.progress as prog

logger = logging.getLogger(__name__)


# ── LlamaIndex global settings ─────────────────────────────────────────────────

def configure_llamaindex() -> None:
    """
    Set the global LlamaIndex LLM and embedding model.
    Called once on first import of any RAG module.

    Embedding backend: Pinecone Inference API (llama-text-embed-v2)
    — vectors are generated server-side on Pinecone's GPUs.
    LLM backend: GroqCloud (openai/gpt-oss-120b or any Groq model).
    """
    LISettings.llm = Groq(
        model=settings.groq_model,
        api_key=settings.groq_api_key,
    )
    LISettings.embed_model = PineconeInferenceEmbedding(
        api_key=settings.pinecone_api_key,
        model=settings.embed_model_name,      # "llama-text-embed-v2"
        output_dim=settings.embed_dimension,  # 1024
    )
    LISettings.chunk_size = 1000
    LISettings.chunk_overlap = 400
    logger.info(
        "LlamaIndex configured — LLM: %s | Embed: %s (dim=%d, via Pinecone Inference)",
        settings.groq_model,
        settings.embed_model_name,
        settings.embed_dimension,
    )


# ── Pinecone index factory ─────────────────────────────────────────────────────

def get_pinecone_store() -> PineconeVectorStore:
    """
    Connect to (or create) the Pinecone index and return a LlamaIndex
    ``PineconeVectorStore`` wrapper.
    """
    pc = Pinecone(api_key=settings.pinecone_api_key)
    existing = [idx.name for idx in pc.list_indexes()]

    if settings.pinecone_index_name not in existing:
        logger.info("Creating Pinecone index '%s'…", settings.pinecone_index_name)
        pc.create_index(
            name=settings.pinecone_index_name,
            dimension=settings.embed_dimension,
            metric="cosine",
            spec=ServerlessSpec(cloud="aws", region=settings.pinecone_environment),
        )

    pinecone_index = pc.Index(settings.pinecone_index_name)
    return PineconeVectorStore(pinecone_index=pinecone_index)


# ── Splitter helpers ───────────────────────────────────────────────────────────

def _build_hierarchical_parser() -> SentenceSplitter:
    """
    Simple flat recursive chunking:
    - chunk_size=1000 chars, overlap=400 chars
    Generic and robust for archival / scanned documents.
    """
    return SentenceSplitter(
        chunk_size=1000,
        chunk_overlap=400,
    )


# ── Document builder ───────────────────────────────────────────────────────────

def ocr_result_to_documents(result: OcrResult) -> list[Document]:
    """
    Convert an ``OcrResult`` into a list of LlamaIndex ``Document`` objects.

    Each page becomes its own Document.
    """
    docs: list[Document] = []
    for page_idx, page_blocks in enumerate(result.pages):
        # Prefer Indra's rich Markdown if available; fallback to line assembly
        if result.page_markdowns and page_idx < len(result.page_markdowns) and result.page_markdowns[page_idx].strip():
            text = result.page_markdowns[page_idx].strip()
        else:
            lines: list[str] = []
            for block in page_blocks:
                if not block.text.strip():
                    continue
                if block.block_type == "heading":
                    lines.append(f"## {block.text.strip()}")
                else:
                    lines.append(block.text.strip())
            text = "\n\n".join(lines)

        # Store only compact metadata per node.
        # Pinecone enforces a 40960-byte limit per vector metadata.
        doc = Document(
            text=text,
            metadata={
                "source": str(result.source_path)[-200:],
                "page": page_idx,
            },
        )
        docs.append(doc)
    return docs


# ── Main ingestion entry point ─────────────────────────────────────────────────

class IngestionPipeline:
    """
    Orchestrates document splitting, embedding, and Pinecone upsert.

    Usage::

        pipeline = IngestionPipeline()
        await pipeline.ingest(ocr_result)
    """

    def __init__(self) -> None:
        configure_llamaindex()
        self._vector_store = get_pinecone_store()
        self._docstore = SimpleDocumentStore()
        self._parser = _build_hierarchical_parser()

    # ── Public ─────────────────────────────────────────────────────────────────

    def ingest(self, result: OcrResult, job_id: str | None = None) -> dict[str, Any]:
        """
        Full ingestion flow:
        1. Convert ``OcrResult`` → LlamaIndex ``Document``s
        2. Parse into hierarchical nodes (parent + child)
        3. Store ALL nodes in the in-memory docstore (for auto-merging)
        4. Embed and upsert LEAF nodes into Pinecone
        """
        documents = ocr_result_to_documents(result)
        logger.info("Ingesting %d page documents from '%s'…", len(documents), result.source_path)

        # ─ Parse into flat 1000-char chunks ────────────────────────────────────
        prog.stage(job_id, "building", "Chunking document into 1000-char nodes…")
        all_nodes: list[BaseNode] = self._parser.get_nodes_from_documents(documents)

        logger.info(
            "Chunking complete — %d nodes from %d document(s)",
            len(all_nodes),
            len(documents),
        )

        # Persist nodes in docstore
        self._docstore.add_documents(all_nodes)

        # ─ Embed + upsert all nodes ──────────────────────────────────────────────
        prog.stage(
            job_id, "embedding",
            f"Embedding {len(all_nodes)} chunks → Pinecone…",
            leaf_count=len(all_nodes),
        )
        storage_ctx = StorageContext.from_defaults(
            vector_store=self._vector_store,
            docstore=self._docstore,
        )
        VectorStoreIndex(
            nodes=all_nodes,
            storage_context=storage_ctx,
            show_progress=True,
        )

        # ─ Emit completion ────────────────────────────────────────────────────
        prog.complete(
            job_id,
            source=result.source_path,
            nodes_total=len(all_nodes),
            nodes_leaf=len(all_nodes),
            markdown=result.markdown,
        )

        return {
            "source": result.source_path,
            "documents": len(documents),
            "nodes_total": len(all_nodes),
            "nodes_leaf": len(all_nodes),
        }

    def ingest_markdown(self, markdown_text: str, source_label: str) -> dict[str, Any]:
        """
        Ingest pre-existing Markdown text (e.g. previously OCR'd content)
        directly, without going through the OCR step.
        """
        doc = Document(text=markdown_text, metadata={"source": source_label[-200:]})
        all_nodes = self._parser.get_nodes_from_documents([doc])

        self._docstore.add_documents(all_nodes)
        storage_ctx = StorageContext.from_defaults(
            vector_store=self._vector_store,
            docstore=self._docstore,
        )
        VectorStoreIndex(nodes=all_nodes, storage_context=storage_ctx, show_progress=True)

        return {
            "source": source_label,
            "nodes_total": len(all_nodes),
            "nodes_leaf": len(all_nodes),
        }

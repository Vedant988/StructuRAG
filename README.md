# StructuRAG — Archival Indic Retrieval System

> **FastAPI · Indra OCR (ONNX CPU) · Pinecone · LlamaIndex · GroqCloud**

StructuRAG digitises handwritten Malayalam archival documents and makes them
semantically searchable through a hierarchical RAG pipeline backed by Pinecone.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────────────┐
│                          StructuRAG Pipeline                             │
│                                                                          │
│  Document Image                                                          │
│       │                                                                  │
│       ▼                                                                  │
│  ┌──────────────────────────────┐                                        │
│  │   Surya OCR Engine           │  Swin encoder + BART decoder           │
│  │   (Malayalam + English)      │  → TextBlock[] with BoundingBox        │
│  └──────────────┬───────────────┘                                        │
│                 │ OcrResult (Markdown + bboxes)                          │
│                 ▼                                                        │
│  ┌──────────────────────────────┐                                        │
│  │   Ingestion Pipeline         │                                        │
│  │                              │  HierarchicalNodeParser                │
│  │   Parent nodes  (1024 tok)   │  → Markdown-header aligned             │
│  │   Child nodes   ( 128 tok)   │  → Sentence-level leaf nodes           │
│  │                              │  → BBox stored in node.metadata        │
│  └──────────────┬───────────────┘                                        │
│                 │                                                        │
│       ┌─────────┴──────────┐                                             │
│       ▼                    ▼                                             │
│  SimpleDocumentStore   Pinecone Index                                    │
│  (all nodes, in-mem)   (leaf embeddings, BGE-small)                      │
│       │                    │                                             │
│       └─────────┬──────────┘                                             │
│                 ▼                                                        │
│  ┌──────────────────────────────┐                                        │
│  │   Retrieval Engine           │                                        │
│  │                              │                                        │
│  │   1. VectorIndexRetriever    │  cosine ANN, MMR re-ranking            │
│  │   2. AutoMergingRetriever    │  leaf → parent promotion               │
│  │   3. Response Synthesizer    │  GroqCloud Llama-3 70B                 │
│  └──────────────┬───────────────┘                                        │
│                 │ QueryResponse (answer + source_nodes + grounding)      │
│                 ▼                                                        │
│            FastAPI REST                                                  │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## Features

| Feature | Detail |
|---|---|
| **OCR** | Indra OCR (Datalab ONNX Engine) — High-speed CPU recognition (80+ Indic & global scripts) |
| **Bounding boxes** | Every text block carries `{x, y, width, height}` in pixel space |
| **Splitting** | `HierarchicalNodeParser` — 1 024 → 256 → 128 token levels |
| **Vector store** | Pinecone Serverless; **BAAI/bge-m3** multilingual embeddings (1024-dim) |
| **Retrieval** | `AutoMergingRetriever` + MMR (`vector_store_query_mode="mmr"`) |
| **LLM** | GroqCloud API — Llama-3 70B / Mixtral-8x7B |
| **Visual grounding** | `data-bbox` spans in Markdown; bbox array in query response |
| **Backend** | FastAPI with lifespan-managed shared state |

---

## Quick Start

### 1. Install

```bash
pip install -e ".[dev]"
```

### 2. Configure

```bash
cp .env.example .env
# Edit .env and fill in PINECONE_API_KEY, GROQ_API_KEY
```

### 3. Run

```bash
python main.py
# or
uvicorn main:app --reload
```

API docs available at http://localhost:8000/docs

---

## API Endpoints

### `POST /ocr`
Upload an image → returns Markdown + `data-bbox` HTML spans.

```bash
curl -X POST http://localhost:8000/ocr \
  -F "file=@document.png"
```

### `POST /ingest/file`
Upload an image → OCR → ingest into Pinecone in one step.

```bash
curl -X POST http://localhost:8000/ingest/file \
  -F "file=@document.png"
```

### `POST /ingest/markdown`
Ingest existing Markdown text directly.

```bash
curl -X POST http://localhost:8000/ingest/markdown \
  -H "Content-Type: application/json" \
  -d '{"markdown": "## Section\n\nText...", "source_label": "doc-001"}'
```

### `POST /query`
Natural-language question → LLM answer + grounding metadata.

```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"question": "Who was granted the land in Thrissur district?"}'
```

**Response schema:**
```json
{
  "answer": "The land was granted to...",
  "query": "Who was granted the land in Thrissur district?",
  "model": "llama3-70b-8192",
  "source_nodes": [
    {
      "node_id": "...",
      "text": "...",
      "score": 0.92,
      "source": "/uploads/scan001.png",
      "page": 2,
      "grounding": [
        {"text": "Thrissur", "bbox": {"x": 120, "y": 340, "width": 150, "height": 22}, "confidence": 0.97}
      ]
    }
  ]
}
```

---

## Project Structure

```
structurag/
├── ocr/
│   ├── __init__.py
│   └── pipeline.py          # SuryaOcrEngine, OcrResult, BoundingBox
├── rag/
│   ├── __init__.py
│   ├── ingestion.py         # IngestionPipeline, HierarchicalNodeParser
│   └── retrieval.py         # RetrievalEngine, AutoMergingRetriever + MMR
├── api/
│   ├── __init__.py
│   └── app.py               # FastAPI app, routes, Pydantic schemas
└── config.py                # Pydantic-settings configuration

tests/
├── test_ocr_pipeline.py
└── test_api.py

main.py                      # ASGI entry point
pyproject.toml
.env.example
```

---

## Running Tests

```bash
pytest -v
```

---

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `PINECONE_API_KEY` | Pinecone API key | **required** |
| `PINECONE_ENVIRONMENT` | Pinecone region | `us-east-1-aws` |
| `PINECONE_INDEX_NAME` | Index name | `structurag-index` |
| `GROQ_API_KEY` | GroqCloud API key | **required** |
| `GROQ_MODEL` | Model ID | `llama3-70b-8192` |
| `EMBED_MODEL_NAME` | HuggingFace embed model | `BAAI/bge-m3` |
| `EMBED_DIMENSION` | Embedding dimension | `1024` |
| `OCR_DEVICE` | `cpu` or `cuda` | `cpu` |
| `APP_PORT` | Server port | `8000` |

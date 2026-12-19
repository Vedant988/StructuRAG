# StructuRAG & Indra OCR Studio — Architecture Guide

Welcome to the **StructuRAG** codebase. This document serves as the navigation map for human engineers and autonomous coding agents. All files adhere strictly to single-responsibility boundaries, explicit naming, and a ~300-line size cap.

---

## 1. System Overview

```
               ┌────────────────────────────────────────────────────────┐
               │         Frontend: Indra OCR Studio (SPA)               │
               │   1:1 SVG Bounding Boxes · Reading Rhythm · Exporters  │
               └───────────────────────┬────────────────────────────────┘
                                       │ HTTP POST /ocr
                                       ▼
┌───────────────────────────────────────────────────────────────────────────────┐
│                           Backend: FastAPI API                                │
│   structurag/api/routes/{system.py, ocr.py, rag.py} · schemas.py              │
└───────────────┬───────────────────────────────────────────────┬───────────────┘
                │                                               │
                ▼                                               ▼
┌───────────────────────────────┐               ┌───────────────────────────────┐
│    Indra OCR Engine (CPU)     │               │     Hierarchical RAG Layer    │
│  ONNX Runtime Layout + Recog  │               │  Pinecone Inference Vectors   │
│  structurag/ocr/engine.py     │               │  Groq LLM Synthesis           │
│  structurag/ocr/models.py     │               │  structurag/rag/{ingest,retr} │
└───────────────────────────────┘               └───────────────────────────────┘
```

---

## 2. Directory Map & Responsibilities

```
StructuRAG/
├── frontend/                     # Pure static SPA (no build step, ES Modules)
│   ├── index.html                # Studio DOM structure, header, split-pane layout
│   ├── css/                      # Modular stylesheets (aggregated by style.css)
│   │   ├── tokens.css            # Palette, fonts, typography reset, motion queries
│   │   ├── layout.css            # Header, 100dvh split-pane grid, pane toolbars
│   │   ├── components.css        # Buttons, toggles, sample presets, dropzone, toast
│   │   ├── stage.css             # 1:1 stage geometry, SVG overlay, laser beam scanner
│   │   ├── output.css            # Editorial typography, reading flow, tables, code slate
│   │   ├── syntax.css            # Markdown / JSON token colours for code slates
│   │   ├── feedback.css          # Processing, error & empty states, drop overlay, toast tones
│   │   └── style.css             # Master CSS import aggregator (<20 lines)
│   └── js/                       # Modular ES6 Javascript architecture
│       ├── dom.js                # Centralized DOM selector dictionary (el)
│       ├── state.js              # Shared reactive state (zoom, hover, backend URL)
│       ├── geometry.js           # normalizeBBox: Zero-drift coordinate transformations
│       ├── presets.js            # Sample archival scans (Marathi, Gazette, Herbarium)
│       ├── stage.js              # Stage sizing, zoomToFit, toggleZoom100OrFit
│       ├── overlay.js            # SVG <rect> rendering with confidence styling
│       ├── output.js             # Rendered flow, Markdown/JSON exports, toast alerts
│       ├── hover-sync.js         # Bidirectional hovering (Stage <-> Output Sheet)
│       ├── api.js                # Backend HTTP adapter with offline simulation fallback
│       ├── file-loader.js        # File drag-and-drop, image loading, PDF.js integration
│       ├── pages.js              # Multi-page PDF: lazy page rendering, page nav, per-page overlays
│       ├── ui-states.js          # Processing / error / empty presentations
│       ├── metrics.js            # Footer metrics & low-confidence review stepper
│       ├── highlight.js          # Escaped Markdown / JSON syntax highlighting
│       └── app.js                # Root application bootstrap (<80 lines)
│
├── structurag/                   # Backend Python package
│   ├── config.py                 # Pydantic v2 application settings from .env
│   ├── progress.py               # Async SSE progress streaming queues
│   ├── embeddings.py             # Pinecone Inference API embedding client
│   ├── ocr/                      # OCR Layer (Indra CPU ONNX Runtime)
│   │   ├── models.py             # BoundingBox, TextBlock, OcrResult
│   │   ├── formatters.py         # Markdown line formatting & data-bbox injection
│   │   ├── tables.py             # Folds cell lines in layout "Table" regions into table + row blocks
│   │   ├── engine.py             # IndraOcrEngine (Surya alias for compatibility)
│   │   ├── pipeline.py           # Backward-compatibility re-export shim
│   │   └── __init__.py           # Clean package exports
│   ├── api/                      # Web API Layer (FastAPI)
│   │   ├── schemas.py            # Pydantic request/response models
│   │   ├── app.py                # FastAPI factory create_app() & lifespan management
│   │   └── routes/               # Modular sub-routers
│   │       ├── system.py         # /health, /, /progress/{job_id}
│   │       ├── ocr.py            # /ocr, /ocr/debug
│   │       └── rag.py            # /query, /ingest/markdown
│   └── rag/                      # Archival indic RAG pipeline
│       ├── models.py             # SourceNode and QueryResponse models
│       ├── ingestion.py          # Chunking & Pinecone embedding upsert
│       └── retrieval.py          # Auto-merging retriever & Groq synthesis
│
├── tests/                        # Pytest automated test suite
│   ├── test_ocr_pipeline.py      # BoundingBox, coordinate normalization, layout tests
│   └── test_api.py               # Health check, /query, and /ingest API integration tests
│
├── Dockerfile                    # Container definition for backend deployment
├── Procfile                      # Process file for Render / PaaS deployment
├── render.yaml                   # Infrastructure-as-code for Render backend
└── vercel.json                   # Static routing & SPA configuration for Vercel
```

---

## 3. Mathematical 1:1 Stage Geometry & Coordinate Pipeline

To eliminate coordinate drift across PDFs and scanned images:

1. **Backend Normalization**:
   - Every `BoundingBox` produces both pixel coordinates (`x`, `y`, `width`, `height`) and normalized ratios (`[0, 1]`) relative to the un-padded page image dimensions (`page_width`, `page_height`).
2. **Frontend SVG ViewBox Lock**:
   - The document `<img>` and the bounding box `<svg>` reside inside the same `.stage-frame` container.
   - The `<svg>` has `position: absolute; inset: 0; width: 100%; height: 100%`.
   - The SVG `viewBox` is dynamically set to `0 0 naturalWidth naturalHeight`.
   - The `.stage-frame` has its pixel dimensions set explicitly to `Math.round(naturalWidth * zoom)` and `Math.round(naturalHeight * zoom)`.
   - Result: Both the image and the vector boxes scale synchronously with **zero pixel drift** at any zoom level (from 15% up to 350%).

---

## 4. Key Developer Entry Points

| Task | File to Inspect |
|---|---|
| **Add a new OCR endpoint / parameter** | [structurag/api/routes/ocr.py](file:///d:/github/StructuRAG/structurag/api/routes/ocr.py) |
| **Modify API request / response schemas** | [structurag/api/schemas.py](file:///d:/github/StructuRAG/structurag/api/schemas.py) |
| **Tweak OCR inference or ONNX threads** | [structurag/ocr/engine.py](file:///d:/github/StructuRAG/structurag/ocr/engine.py) |
| **Change bounding box normalization** | [structurag/ocr/models.py](file:///d:/github/StructuRAG/structurag/ocr/models.py) & [frontend/js/geometry.js](file:///d:/github/StructuRAG/frontend/js/geometry.js) |
| **Customize right pane reading flow or badges** | [frontend/js/output.js](file:///d:/github/StructuRAG/frontend/js/output.js) & [frontend/css/output.css](file:///d:/github/StructuRAG/frontend/css/output.css) |
| **Add / edit sample preset scans** | [frontend/js/presets.js](file:///d:/github/StructuRAG/frontend/js/presets.js) |
| **Adjust zoom, auto-fit, or stage controls** | [frontend/js/stage.js](file:///d:/github/StructuRAG/frontend/js/stage.js) |

---

## 5. Deployment Options

### Frontend (Vercel with No GitHub)
The frontend is a pure static single-page application. Because Vercel CLI supports direct folder deployments:
```bash
npx vercel deploy frontend --prod
```
This uploads `frontend/` straight to Vercel's Edge CDN without requiring a GitHub repository or remote push.

### Backend (Render / Docker)
The backend runs via Uvicorn:
```bash
uvicorn structurag.api.app:create_app --factory --host 0.0.0.0 --port 8000
```
Or via Docker:
```bash
docker build -t structurag-api .
docker run -p 8000:8000 structurag-api
```

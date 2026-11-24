import os
import uuid
from pathlib import Path

# Torch is no longer needed — Indra OCR runs entirely on CPU via ONNX Runtime!
import streamlit as st

st.set_page_config(page_title="StructuRAG Workspace", page_icon="✨", layout="wide")

from structurag.config import settings
from structurag.rag import IngestionPipeline, RetrievalEngine
from debug_ocr.visualize_pipeline import run as run_visualizer

# ── Custom Styling ─────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .stApp { background-color: #080d1a !important; color: #e2e8f0; }
    [data-testid="stSidebar"] { background-color: #0d1426 !important; border-right: 1px solid rgba(255,255,255,0.05); }
    div.stButton > button:first-child {
        background: linear-gradient(135deg, #f59e0b, #d97706);
        color: black !important; border: none;
        box-shadow: 0 4px 14px rgba(245, 158, 11, 0.25);
        font-weight: 600;
    }
    div.stButton > button:first-child:hover { transform: translateY(-1px); box-shadow: 0 6px 20px rgba(245,158,11,0.4); }
    h1, h2, h3 { color: #f59e0b !important; }
    .stTabs [data-baseweb="tab-list"] { gap: 8px; }
    .stTabs [data-baseweb="tab"] { background: rgba(255,255,255,0.04); border-radius: 8px; color: #94a3b8; }
    .stTabs [aria-selected="true"] { background: rgba(245,158,11,0.15) !important; color: #f59e0b !important; }
</style>
""", unsafe_allow_html=True)

# ── Cached Engines ─────────────────────────────────────────────────────────────
@st.cache_resource(show_spinner=False)
def load_engines():
    ingest = IngestionPipeline()
    retrieval = RetrievalEngine(docstore=ingest._docstore)
    return ingest, retrieval

with st.spinner("⚙️ Loading RAG engines..."):
    ingest_pipeline, retrieval_engine = load_engines()

# ── Header ─────────────────────────────────────────────────────────────────────
st.title("✨ StructuRAG — Archival Document Intelligence")
st.caption("OCR-powered document search & retrieval engine — Malaysian / Indic archival documents")

tab_upload, tab_search = st.tabs(["📤 Upload & Process", "💬 Search & Chat"])

# ── TAB 1: UNIFIED Upload → Debug → Ingest ────────────────────────────────────
with tab_upload:
    st.header("Document Processing Pipeline")
    st.markdown(
        "Upload a scanned document. The pipeline will run **once**: "
        "OCR → visual debug artifacts → Pinecone ingestion."
    )

    uploaded_file = st.file_uploader(
        "Drop your scanned document or PDF here (PDF / PNG / JPG / WEBP)",
        type=["png", "jpg", "jpeg", "webp", "pdf"],
    )

    if uploaded_file is not None:
        file_bytes = uploaded_file.read()
        suffix = Path(uploaded_file.name).suffix or ".jpg"
        tmp_path = settings.upload_dir / f"{uuid.uuid4().hex}{suffix}"
        with open(tmp_path, "wb") as f:
            f.write(file_bytes)

        col_img, col_ctrl = st.columns([2, 1])
        with col_img:
            st.image(file_bytes, caption=f"📄 {uploaded_file.name}", use_column_width=True)
        with col_ctrl:
            st.markdown("#### Pipeline Options")
            do_ingest = st.checkbox("Ingest into Pinecone database", value=True)
            run_btn = st.button("🚀 Run Full Pipeline", use_container_width=True)

        if run_btn:
            # ── SINGLE OCR Run via the Visual Debugger ─────────────────────────
            with st.spinner("🔍 Running Surya Detection + Recognition (this is the only OCR run)..."):
                try:
                    out_dir, text_lines = run_visualizer(
                        str(tmp_path), device=settings.ocr_device
                    )
                    st.success(f"✅ OCR complete — {len(text_lines)} text lines extracted")

                    # Store in session so user can re-ingest without re-running
                    st.session_state["last_out_dir"] = out_dir
                    st.session_state["last_text_lines"] = text_lines
                    st.session_state["last_tmp_path"] = str(tmp_path)

                except Exception as e:
                    st.error(f"OCR failed: {e}")
                    st.stop()

            # ── Show Debug Artifacts (from the same run) ───────────────────────
            st.markdown("---")
            st.subheader("🐛 Pipeline Debug Artifacts")
            st.caption(f"Output folder: `{out_dir}`")

            dcol1, dcol2 = st.columns(2)
            with dcol1:
                heatmap = out_dir / "02_heatmap.png"
                if heatmap.exists():
                    st.image(str(heatmap), caption="SegFormer Heatmap (text probability)", use_column_width=True)
            with dcol2:
                boxes = out_dir / "03_detected_boxes.png"
                if boxes.exists():
                    st.image(str(boxes), caption="Detected Polygon Boxes", use_column_width=True)

            overlay = out_dir / "05_final_overlay.png"
            if overlay.exists():
                st.image(str(overlay), caption="Final Recognition Overlay (green=confident, red=uncertain)", use_column_width=True)

            report = out_dir / "06_report.txt"
            if report.exists():
                with st.expander("📄 View Raw OCR Report"):
                    st.code(report.read_text(encoding="utf-8"), language="text")

            # ── Pinecone Ingestion (optional, reuses text_lines) ───────────────
            if do_ingest:
                st.markdown("---")
                with st.spinner("📡 Generating embeddings and upserting to Pinecone..."):
                    try:
                        extracted_text = "\n\n".join(
                            line.text for line in text_lines if line.text.strip()
                        )
                        stats = ingest_pipeline.ingest_markdown(
                            extracted_text,
                            source_label=uploaded_file.name,
                        )
                        st.success(
                            f"✅ Ingested into Pinecone!  "
                            f"{stats['nodes_total']} chunks created from {len(text_lines)} OCR lines."
                        )
                    except Exception as e:
                        st.error(f"Ingestion failed: {e}")

# ── TAB 2: SEARCH ─────────────────────────────────────────────────────────────
with tab_search:
    st.header("Query the RAG Archive")
    st.markdown("Ask anything about the ingested archival documents.")

    query = st.text_input(
        "Your question:",
        placeholder="e.g. What does the letter say about Junagadh?"
    )
    top_k = st.slider("Number of source passages to retrieve", 2, 20, 8)

    if st.button("🔍 Search", use_container_width=False) and query.strip():
        with st.spinner("Searching Pinecone & generating answer..."):
            try:
                response = retrieval_engine.query(query)
                st.markdown("### 🤖 Answer")
                st.info(response.answer)

                st.markdown("### 📚 Source Passages")
                for i, node in enumerate(response.source_nodes):
                    score = node.get("score", 0.0)
                    text = node.get("text", "")
                    src = node.get("metadata", {}).get("source", "unknown")
                    with st.expander(f"Source {i+1}  ·  score={score:.3f}  ·  {Path(src).name}"):
                        st.write(text)
            except Exception as e:
                st.error(f"Query failed: {e}")
    elif not query.strip() and st.session_state.get("search_clicked"):
        st.warning("Please enter a question first.")

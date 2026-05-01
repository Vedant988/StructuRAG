import re

with open('structurag/rag/ingestion.py', 'r', encoding='utf-8') as f:
    content = f.read()

# ---- Fix 1: Simplify ingest() method body ----
old_ingest_body = re.search(
    r'(        # \u2500 Parse hierarchy.*?nodes_leaf\": len\(leaf_nodes\),\s*\})',
    content, flags=re.DOTALL
)
if old_ingest_body:
    new_ingest_body = '''        # \u2500 Flat chunking: 1000 chars / 400 overlap \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500
        prog.stage(job_id, "building", "Chunking document into 1000-char nodes...")
        all_nodes = self._parser.get_nodes_from_documents(documents)

        logger.info("Chunking complete \u2014 %d nodes from %d documents", len(all_nodes), len(documents))
        self._docstore.add_documents(all_nodes)

        # \u2500 Embed + upsert all nodes \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500
        prog.stage(job_id, "embedding", f"Embedding {len(all_nodes)} chunks \u2192 Pinecone...", leaf_count=len(all_nodes))
        storage_ctx = StorageContext.from_defaults(
            vector_store=self._vector_store,
            docstore=self._docstore,
        )
        VectorStoreIndex(nodes=all_nodes, storage_context=storage_ctx, show_progress=True)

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
        }'''
    content = content[:old_ingest_body.start()] + new_ingest_body + content[old_ingest_body.end():]
    print(f"Fix 1 applied (ingest body replaced: chars {old_ingest_body.start()}-{old_ingest_body.end()})")
else:
    print("Fix 1 FAILED — pattern not found")

# ---- Fix 2: Simplify ingest_markdown() ----
old_md = re.search(
    r'(        doc = Document\(text=markdown_text.*?nodes_leaf\": len\(leaf_nodes\),\s*\})',
    content, flags=re.DOTALL
)
if old_md:
    new_md = '''        doc = Document(text=markdown_text, metadata={"source": source_label[-200:]})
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
        }'''
    content = content[:old_md.start()] + new_md + content[old_md.end():]
    print("Fix 2 applied (ingest_markdown simplified)")
else:
    print("Fix 2 FAILED — pattern not found")

with open('structurag/rag/ingestion.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Done.")

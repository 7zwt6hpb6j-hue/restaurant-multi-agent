"""RAG pipeline orchestration."""

from pathlib import Path

from app.rag.chunker import split_documents
from app.rag.loader import load_directory
from app.rag.retriever import get_retriever
from app.rag.vector_store import get_vector_store, reset_vector_store


def ingest_knowledge_base(data_dir: str | Path, reset: bool = False) -> dict:
    if reset:
        reset_vector_store()
    documents = load_directory(data_dir)
    chunks = split_documents(documents)
    count = get_vector_store().add_documents(chunks)
    return {"files": len(documents), "chunks": count}


def rag_query(query: str, category: str | None = None, trace_id: str = "") -> dict:
    retriever = get_retriever()
    hits = retriever.retrieve(query, category=category, trace_id=trace_id)
    for hit in hits:
        hit["snippet"] = retriever.extract_snippet(hit["content"], query)
    context = retriever.build_context(hits)
    return {"query": query, "hits": hits, "context": context}

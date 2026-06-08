"""Milvus vector store with FAISS local fallback."""

from typing import Any, Optional
from uuid import uuid4

from langchain_core.documents import Document

from app.config import get_settings
from app.rag.embedder import get_embedder
from app.utils.logging import logger


class VectorStore:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.embedder = get_embedder()
        self._milvus = None
        self._faiss_index = None
        self._faiss_docs: list[dict[str, Any]] = []
        self._use_milvus = False
        self._connect_milvus()

    def _connect_milvus(self) -> None:
        try:
            from pymilvus import Collection, CollectionSchema, DataType, FieldSchema, connections, utility

            connections.connect(
                alias="default",
                host=self.settings.milvus_host,
                port=str(self.settings.milvus_port),
                timeout=3,
            )
            if not utility.has_collection(self.settings.milvus_collection):
                fields = [
                    FieldSchema(name="id", dtype=DataType.VARCHAR, is_primary=True, max_length=64),
                    FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=self.settings.milvus_dim),
                    FieldSchema(name="content", dtype=DataType.VARCHAR, max_length=65535),
                    FieldSchema(name="source", dtype=DataType.VARCHAR, max_length=256),
                    FieldSchema(name="category", dtype=DataType.VARCHAR, max_length=64),
                ]
                schema = CollectionSchema(fields, description="Restaurant knowledge base")
                Collection(name=self.settings.milvus_collection, schema=schema)
                col = Collection(self.settings.milvus_collection)
                col.create_index(
                    field_name="embedding",
                    index_params={"index_type": "IVF_FLAT", "metric_type": "IP", "params": {"nlist": 128}},
                )
            self._milvus = Collection(self.settings.milvus_collection)
            self._milvus.load()
            self._use_milvus = True
            logger.info("Connected to Milvus vector store")
        except Exception as exc:
            logger.warning(f"Milvus unavailable, fallback to FAISS: {exc}")
            self._init_faiss()

    def _init_faiss(self) -> None:
        import faiss

        self._faiss_index = faiss.IndexFlatIP(self.settings.milvus_dim)
        self._faiss_docs = []

    def add_documents(self, documents: list[Document]) -> int:
        if not documents:
            return 0
        texts = [d.page_content for d in documents]
        vectors = self.embedder.embed_documents(texts)

        if self._use_milvus and self._milvus:
            ids = [uuid4().hex for _ in documents]
            sources = [d.metadata.get("source", "") for d in documents]
            categories = [d.metadata.get("category", "general") for d in documents]
            self._milvus.insert([ids, vectors, texts, sources, categories])
            self._milvus.flush()
            return len(documents)

        import numpy as np

        arr = np.array(vectors, dtype="float32")
        self._faiss_index.add(arr)
        for doc, vec in zip(documents, vectors):
            self._faiss_docs.append(
                {
                    "content": doc.page_content,
                    "source": doc.metadata.get("source", ""),
                    "category": doc.metadata.get("category", "general"),
                    "embedding": vec,
                }
            )
        return len(documents)

    def search(self, query: str, top_k: int | None = None, category: str | None = None) -> list[dict[str, Any]]:
        settings = get_settings()
        k = top_k or settings.rag_top_k
        query_vec = self.embedder.embed_query(query)

        if self._use_milvus and self._milvus:
            expr = f'category == "{category}"' if category else None
            results = self._milvus.search(
                data=[query_vec],
                anns_field="embedding",
                param={"metric_type": "IP", "params": {"nprobe": 16}},
                limit=k,
                expr=expr,
                output_fields=["content", "source", "category"],
            )
            hits = []
            for group in results:
                for item in group:
                    hits.append(
                        {
                            "content": item.entity.get("content"),
                            "source": item.entity.get("source"),
                            "category": item.entity.get("category"),
                            "score": float(item.score),
                        }
                    )
            return hits

        import numpy as np

        if not self._faiss_docs:
            return []
        arr = np.array([query_vec], dtype="float32")
        scores, indices = self._faiss_index.search(arr, min(k, len(self._faiss_docs)))
        hits = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0:
                continue
            doc = self._faiss_docs[idx]
            if category and doc.get("category") != category:
                continue
            hits.append(
                {
                    "content": doc["content"],
                    "source": doc["source"],
                    "category": doc["category"],
                    "score": float(score),
                }
            )
        return hits[:k]

    @property
    def document_count(self) -> int:
        if self._use_milvus and self._milvus:
            return self._milvus.num_entities
        return len(self._faiss_docs)


_store: Optional[VectorStore] = None


def get_vector_store() -> VectorStore:
    global _store
    if _store is None:
        _store = VectorStore()
    return _store


def reset_vector_store() -> None:
    """Clear singleton so next ingest starts fresh (used by seed script)."""
    global _store
    if _store and _store._use_milvus and _store._milvus:
        try:
            from pymilvus import utility

            name = _store.settings.milvus_collection
            if utility.has_collection(name):
                from pymilvus import Collection

                Collection(name).drop()
        except Exception:
            pass
    _store = None

    try:
        from app.rag import retriever as retriever_mod

        retriever_mod._retriever = None
    except Exception:
        pass

"""Embedding service with lightweight fallback (no GPU/torch required)."""

import hashlib
import math
import re
from typing import Optional


class EmbeddingService:
    def __init__(self) -> None:
        from app.config import get_settings

        settings = get_settings()
        self.dim = settings.milvus_dim
        self.model_name = settings.embedding_model
        self._st_model = None
        self._use_st = False
        self._try_load_sentence_transformers()

    def _try_load_sentence_transformers(self) -> None:
        try:
            from sentence_transformers import SentenceTransformer

            self._st_model = SentenceTransformer(self.model_name)
            self._use_st = True
        except Exception:
            self._use_st = False

    def _hash_embed(self, text: str) -> list[float]:
        tokens = re.findall(r"[\u4e00-\u9fffA-Za-z0-9]+", text.lower())
        vec = [0.0] * self.dim
        if not tokens:
            vec[0] = 1.0
            return vec
        for token in tokens:
            digest = hashlib.md5(token.encode()).digest()
            for i in range(self.dim):
                vec[i] += digest[i % len(digest)] / 255.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if self._use_st and self._st_model:
            vectors = self._st_model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
            return vectors.tolist()
        return [self._hash_embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


_embedder: Optional[EmbeddingService] = None


def get_embedder() -> EmbeddingService:
    global _embedder
    if _embedder is None:
        _embedder = EmbeddingService()
    return _embedder

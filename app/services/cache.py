"""Redis cache for hot Q&A and session context."""

import hashlib
import json
from typing import Any, Optional

import redis

from app.config import get_settings


class CacheService:
    def __init__(self) -> None:
        settings = get_settings()
        self._ttl = settings.redis_cache_ttl
        try:
            self._client = redis.Redis(
                host=settings.redis_host,
                port=settings.redis_port,
                db=settings.redis_db,
                decode_responses=True,
                socket_connect_timeout=1,
                socket_timeout=1,
            )
            self._client.ping()
            self.available = True
        except (redis.RedisError, OSError):
            self._client = None
            self.available = False

    @staticmethod
    def _key(prefix: str, raw: str) -> str:
        digest = hashlib.md5(raw.encode()).hexdigest()
        return f"restaurant:{prefix}:{digest}"

    def get_qa_cache(self, question: str) -> Optional[dict[str, Any]]:
        if not self.available or not self._client:
            return None
        data = self._client.get(self._key("qa", question.strip().lower()))
        return json.loads(data) if data else None

    def set_qa_cache(self, question: str, answer: dict[str, Any]) -> None:
        if not self.available or not self._client:
            return
        self._client.setex(
            self._key("qa", question.strip().lower()),
            self._ttl,
            json.dumps(answer, ensure_ascii=False),
        )


_cache: Optional[CacheService] = None


def get_cache() -> CacheService:
    global _cache
    if _cache is None:
        _cache = CacheService()
    return _cache

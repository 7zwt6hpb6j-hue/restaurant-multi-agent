"""Multi-turn conversation session storage (Redis-backed)."""

import json
import uuid
from typing import Any, Optional

from app.services.cache import get_cache


class SessionService:
    MAX_MESSAGES = 20
    TTL = 86400  # 24h

    def __init__(self) -> None:
        self._cache = get_cache()

    @staticmethod
    def new_session_id() -> str:
        return uuid.uuid4().hex[:16]

    def _key(self, session_id: str) -> str:
        return f"restaurant:session:{session_id}"

    def get_history(self, session_id: str) -> list[dict[str, str]]:
        if not session_id or not self._cache.available or not self._cache._client:
            return []
        raw = self._cache._client.get(self._key(session_id))
        return json.loads(raw) if raw else []

    def append(self, session_id: str, role: str, content: str) -> None:
        if not session_id or not self._cache.available or not self._cache._client:
            return
        history = self.get_history(session_id)
        history.append({"role": role, "content": content})
        history = history[-self.MAX_MESSAGES :]
        self._cache._client.setex(
            self._key(session_id),
            self.TTL,
            json.dumps(history, ensure_ascii=False),
        )

    def format_context(self, session_id: str, limit: int = 6) -> str:
        history = self.get_history(session_id)
        if not history:
            return ""
        lines = [f"{m['role']}: {m['content']}" for m in history[-limit:]]
        return "【对话历史】\n" + "\n".join(lines)


_session: Optional[SessionService] = None


def get_session_service() -> SessionService:
    global _session
    if _session is None:
        _session = SessionService()
    return _session

"""Sensitive word filter for complaint content."""

import re
from typing import Tuple

DEFAULT_SENSITIVE_WORDS = [
    "辱骂",
    "傻逼",
    "去死",
    "滚蛋",
    "垃圾店",
    "黑店",
    "投诉到工商局",
    "曝光你们",
    "人身攻击",
]


class SensitiveFilter:
    def __init__(self, words: list[str] | None = None) -> None:
        self.words = words or DEFAULT_SENSITIVE_WORDS
        pattern = "|".join(re.escape(w) for w in self.words)
        self._pattern = re.compile(pattern, re.IGNORECASE)

    def check(self, text: str) -> Tuple[bool, list[str]]:
        matched = self._pattern.findall(text)
        return bool(matched), matched

    def sanitize(self, text: str, replacement: str = "***") -> str:
        return self._pattern.sub(replacement, text)


_filter: SensitiveFilter | None = None


def get_sensitive_filter() -> SensitiveFilter:
    global _filter
    if _filter is None:
        _filter = SensitiveFilter()
    return _filter

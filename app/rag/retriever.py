"""Multi-path RAG retriever: vector + keyword hybrid with intent-aware reranking."""

import re
from typing import Any

from app.config import get_settings
from app.rag.vector_store import get_vector_store
from app.utils.logging import log_rag_hit

# 查询意图 → 优先知识库分类
INTENT_CATEGORY_MAP = {
    "配送": ["operations", "kitchen"],
    "外卖": ["operations", "kitchen"],
    "超时": ["operations", "kitchen"],
    "投诉": ["kitchen", "operations"],
    "客诉": ["kitchen"],
    "差评": ["kitchen"],
    "退款": ["kitchen"],
    "配方": ["dishes"],
    "制作": ["dishes", "kitchen"],
    "菜品": ["dishes"],
    "会员": ["dishes", "operations"],
    "活动": ["operations"],
    "营业": ["operations"],
    "库存": ["kitchen"],
    "后厨": ["kitchen"],
}

CATEGORY_LABELS = {
    "dishes": "菜品知识",
    "operations": "门店运营",
    "kitchen": "后厨/客诉",
}

# 查询中的核心词（用于过滤无关结果）
CORE_INTENT_TERMS = {
    "配送": ["配送", "超时", "外卖"],
    "超时": ["超时", "配送", "补偿"],
    "投诉": ["投诉", "客诉", "差评", "退款"],
    "配方": ["配方", "制作", "主料"],
    "会员": ["会员", "积分", "权益"],
    "营业": ["营业", "时间"],
}


def _query_terms(query: str) -> list[str]:
    """拆分中文查询为有效检索词（避免整句作为一个 token）。"""
    stop = {"怎么", "如何", "什么", "哪些", "吗", "呢", "办", "啊", "的", "了"}
    terms: set[str] = set()
    for m in re.finditer(r"[\u4e00-\u9fff]+", query):
        seg = m.group()
        if len(seg) <= 4:
            terms.add(seg)
        for i in range(len(seg) - 1):
            bg = seg[i : i + 2]
            if bg not in stop:
                terms.add(bg)
    for kw in INTENT_CATEGORY_MAP:
        if kw in query:
            terms.add(kw)
    if "配送" in query and "超时" in query:
        terms.add("配送超时")
    return [t for t in terms if t not in stop and len(t) >= 2]


def _core_terms(query: str) -> list[str]:
    cores: list[str] = []
    for trigger, related in CORE_INTENT_TERMS.items():
        if trigger in query:
            cores.extend(related)
    return list(dict.fromkeys(cores)) or _query_terms(query)[:3]


class HybridRetriever:
    def __init__(self) -> None:
        self.store = get_vector_store()
        self.settings = get_settings()

    def _tokenize(self, text: str) -> list[str]:
        return re.findall(r"[\u4e00-\u9fff]{2,}|[A-Za-z0-9]+", text.lower())

    def _infer_categories(self, query: str) -> list[str]:
        cats: list[str] = []
        for keyword, categories in INTENT_CATEGORY_MAP.items():
            if keyword in query:
                for c in categories:
                    if c not in cats:
                        cats.append(c)
        return cats

    def _keyword_score(self, query: str, content: str, source: str = "") -> float:
        tokens = _query_terms(query)
        if not tokens:
            return 0.0
        text = content + " " + source
        token_hits = sum(1 for t in tokens if t in text)
        token_ratio = token_hits / len(tokens)

        phrase_bonus = 0.0
        if "配送超时" in query and "配送超时" in text:
            phrase_bonus += 0.35
        if "超时" in query and "超时" in text:
            phrase_bonus += 0.2

        core = _core_terms(query)
        core_hits = sum(1 for c in core if c in text)
        core_bonus = (core_hits / len(core)) * 0.25 if core else 0.0

        return min(1.0, token_ratio * 0.55 + phrase_bonus + core_bonus)

    def _category_boost(self, category: str, preferred: list[str]) -> float:
        if not preferred:
            return 0.0
        if category in preferred:
            return 0.12 * (len(preferred) - preferred.index(category))
        return -0.08

    def _source_boost(self, query: str, source: str) -> float:
        """配送超时类问题优先专用政策文档，降低通用管理手册误排。"""
        src = source.lower()
        if "配送" in query and "超时" in query:
            if "delivery_policy" in src:
                return 0.18
            if "complaint_sop" in src:
                return 0.14
            if "management" in src:
                return -0.06
        if "投诉" in query or "客诉" in query:
            if "complaint_sop" in src:
                return 0.15
        return 0.0

    def retrieve(
        self,
        query: str,
        top_k: int | None = None,
        category: str | None = None,
        trace_id: str = "",
    ) -> list[dict[str, Any]]:
        k = top_k or self.settings.rag_top_k
        preferred_cats = [category] if category else self._infer_categories(query)

        vector_hits = self.store.search(query, top_k=k * 3, category=category)

        # 有意图时补充按分类检索，提高相关文档召回
        if preferred_cats and not category:
            seen = {h["content"][:80] for h in vector_hits}
            for cat in preferred_cats[:2]:
                extra = self.store.search(query, top_k=k, category=cat)
                for hit in extra:
                    key = hit["content"][:80]
                    if key not in seen:
                        vector_hits.append(hit)
                        seen.add(key)

        merged: dict[str, dict[str, Any]] = {}
        for hit in vector_hits:
            key = hit["content"][:80]
            kw = self._keyword_score(query, hit["content"], hit.get("source", ""))
            cat_boost = self._category_boost(hit.get("category", ""), preferred_cats)
            src_boost = self._source_boost(query, hit.get("source", ""))
            # 关键词权重提高，减少向量误召回
            hit["keyword_score"] = round(kw, 4)
            hit["score"] = round(hit["score"] * 0.55 + kw * 0.35 + cat_boost + src_boost, 4)
            hit["category_label"] = CATEGORY_LABELS.get(hit.get("category", ""), hit.get("category", ""))
            merged[key] = hit

        results = sorted(merged.values(), key=lambda x: x["score"], reverse=True)

        # 强意图查询：剔除核心词完全未命中的噪声结果
        core = _core_terms(query)
        if core:
            relevant = [
                r
                for r in results
                if r["keyword_score"] >= 0.2
                or any(c in r["content"] for c in core)
            ]
            if relevant:
                results = relevant

        # 过滤低相关度尾部
        results = [r for r in results if r["keyword_score"] >= 0.1 or r["score"] >= 0.7]

        filtered = [r for r in results if r["score"] >= self.settings.rag_score_threshold]
        final = filtered[:k] if filtered else results[:k]
        log_rag_hit(query, final, trace_id)
        return final

    def build_context(self, hits: list[dict[str, Any]]) -> str:
        if not hits:
            return "未检索到相关知识，请基于通用餐饮常识谨慎回答。"
        blocks = []
        for i, hit in enumerate(hits, 1):
            blocks.append(
                f"[片段{i}] 来源:{hit.get('source', 'unknown')} | 分类:{hit.get('category_label', hit.get('category', ''))}\n"
                f"{hit['content']}"
            )
        return "\n\n".join(blocks)

    @staticmethod
    def extract_snippet(content: str, query: str, max_len: int = 180) -> str:
        """提取与查询最相关的文本片段，供前端展示。"""
        lines = [
            ln.strip()
            for ln in content.split("\n")
            if ln.strip() and not ln.startswith("#") and not ln.startswith("|--")
        ]
        terms = _query_terms(query)
        core = _core_terms(query)

        best_line, best_score = "", -1.0
        for line in lines:
            if line.startswith("|") and "---" in line:
                continue
            score = 0.0
            for t in terms:
                if t in line:
                    score += len(t) * 0.5
            for c in core:
                if c in line:
                    score += 2.0
            if "配送超时" in query and "超时" in line:
                score += 3.0
            if "超时" in query and "超时" not in line and "配送超时" not in line:
                score -= 4.0
            if score > best_score:
                best_score = score
                best_line = line

        snippet = best_line if best_score > 0 else (lines[0] if lines else content[:max_len])
        snippet = re.sub(r"^[-*]\s*", "", snippet)
        snippet = re.sub(r"^\d+\.\s*", "", snippet)
        snippet = re.sub(r"\*+", "", snippet)
        snippet = re.sub(r"^\|", "", snippet).strip()
        if len(snippet) > max_len:
            snippet = snippet[: max_len - 3] + "..."
        return snippet


_retriever: HybridRetriever | None = None


def get_retriever() -> HybridRetriever:
    global _retriever
    if _retriever is None:
        _retriever = HybridRetriever()
    return _retriever

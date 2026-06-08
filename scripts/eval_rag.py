"""RAG retrieval evaluation script. Usage: python scripts/eval_rag.py"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.rag.retriever import get_retriever  # noqa: E402


def eval_rag(top_k: int = 5) -> dict:
    pairs_path = ROOT / "data" / "eval" / "qa_pairs.json"
    pairs = json.loads(pairs_path.read_text(encoding="utf-8"))
    retriever = get_retriever()

    hit = 0
    details = []
    for item in pairs:
        query = item["query"]
        keywords = item["keywords"]
        hits = retriever.retrieve(query, top_k=top_k)
        context = " ".join(h["content"] for h in hits)
        matched = any(kw in context for kw in keywords)
        if matched:
            hit += 1
        details.append({"query": query, "hit": matched, "top_score": hits[0]["score"] if hits else 0})

    total = len(pairs)
    rate = round(hit / total * 100, 1) if total else 0
    return {"total": total, "hit": hit, "hit_at_k": f"{rate}%", "details": details}


if __name__ == "__main__":
    result = eval_rag()
    print(f"RAG Hit@{5}: {result['hit']}/{result['total']} = {result['hit_at_k']}")
    for d in result["details"]:
        mark = "OK" if d["hit"] else "X"
        print(f"  {mark} {d['query']} (score={d['top_score']})")

"""Unit tests for core modules."""

from app.agents.graph import route_intent
from app.agents.operations_planner import _default_plan
from app.agents.trace import get_trace_steps, start_trace
from app.rag.chunker import simple_chunk
from app.rag.loader import load_directory
from app.services.sensitive_filter import SensitiveFilter


def test_sensitive_filter_detects_bad_words():
    f = SensitiveFilter()
    blocked, words = f.check("你们就是黑店，垃圾店！")
    assert blocked is True
    assert len(words) >= 1


def test_sensitive_filter_passes_normal_text():
    f = SensitiveFilter()
    blocked, _ = f.check("菜品偏咸，希望改进")
    assert blocked is False


def test_chunker_splits_text():
    text = "。".join(["测试句子"] * 50)
    chunks = simple_chunk(text, chunk_size=100, overlap=10)
    assert len(chunks) > 1


def test_load_knowledge_directory():
    docs = load_directory("data/knowledge")
    assert len(docs) >= 3


def test_route_intent_keywords():
    start_trace()
    state = route_intent(
        {
            "messages": [],
            "user_input": "今日营业额多少",
            "route": "",
            "result": {},
            "trace_id": "test",
            "session_id": "",
            "history_context": "",
            "retry_count": 0,
            "error": "",
            "steps": [],
        }
    )
    assert state["route"] == "operations"
    assert len(get_trace_steps()) >= 1


def test_operations_plan_default():
    plan = _default_plan("库存需要采购什么")
    assert "query_inventory" in plan

"""Individual business agents."""

import json
import re
from typing import Any

from app.agents.operations_planner import run_plan_execute
from app.agents.trace import StepTimer
from app.prompts.templates import (
    COMPLAINT_SYSTEM,
    CONSULTATION_SYSTEM,
    FEW_SHOT_EXAMPLES,
    KNOWLEDGE_QA_SYSTEM,
)
from app.rag.retriever import get_retriever
from app.services.llm import get_llm
from app.services.sensitive_filter import get_sensitive_filter


def _parse_json(text: str) -> dict[str, Any]:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass
    return {"raw": text}


def _build_input(user_input: str, history_context: str = "") -> str:
    if history_context:
        return f"{history_context}\n\n【当前问题】\n{user_input}"
    return user_input


class ConsultationAgent:
    name = "consultation"

    def run(self, user_input: str, trace_id: str = "", history_context: str = "") -> dict[str, Any]:
        llm = get_llm()
        with StepTimer("rag", "检索餐饮知识库", agent=self.name):
            retriever = get_retriever()
            hits = retriever.retrieve(user_input, trace_id=trace_id)
            context = retriever.build_context(hits)
        prompt = f"{CONSULTATION_SYSTEM}\n{FEW_SHOT_EXAMPLES}\n\n【知识库参考】\n{context}"
        with StepTimer("llm", "生成咨询回复", agent=self.name):
            reply = llm.chat(prompt, _build_input(user_input, history_context), trace_id=trace_id)
        parsed = _parse_json(reply)
        parsed.setdefault("reply", reply)
        parsed["agent"] = self.name
        parsed["rag_hits"] = len(hits)
        return parsed


class KnowledgeAgent:
    name = "knowledge"

    def run(self, user_input: str, trace_id: str = "", history_context: str = "") -> dict[str, Any]:
        llm = get_llm()
        with StepTimer("rag", "检索内部文档", agent=self.name):
            retriever = get_retriever()
            hits = retriever.retrieve(user_input, trace_id=trace_id)
            context = retriever.build_context(hits)
        prompt = f"{KNOWLEDGE_QA_SYSTEM}\n\n【检索片段】\n{context}"
        with StepTimer("llm", "生成知识库回答", agent=self.name):
            reply = llm.chat(prompt, _build_input(user_input, history_context), trace_id=trace_id)
        parsed = _parse_json(reply)
        parsed.setdefault("answer", reply)
        parsed["agent"] = self.name
        parsed["sources"] = [h.get("source") for h in hits]
        return parsed


class OperationsAgent:
    name = "operations"

    def run(self, user_input: str, trace_id: str = "", history_context: str = "") -> dict[str, Any]:
        query = _build_input(user_input or "生成今日门店运营简报", history_context)
        return run_plan_execute(query, trace_id=trace_id)


class ComplaintAgent:
    name = "complaint"

    def run(self, user_input: str, trace_id: str = "", history_context: str = "") -> dict[str, Any]:
        sensitive = get_sensitive_filter()
        blocked, words = sensitive.check(user_input)
        sanitized = sensitive.sanitize(user_input)

        llm = get_llm()
        prompt = COMPLAINT_SYSTEM
        if blocked:
            prompt += f"\n注意：输入含敏感词 {words}，回复需保持专业克制。"

        with StepTimer("llm", "客诉分析与分级", agent=self.name):
            reply = llm.chat(prompt, _build_input(sanitized, history_context), trace_id=trace_id)
        parsed = _parse_json(reply)
        parsed.setdefault("summary", reply)
        parsed["agent"] = self.name
        parsed["sensitive_blocked"] = blocked
        parsed["matched_words"] = words
        if parsed.get("severity") == "critical" or parsed.get("escalate"):
            parsed["notify_admin"] = True
        return parsed


def extract_display_text(result: dict[str, Any]) -> str:
    return (
        result.get("reply")
        or result.get("answer")
        or result.get("summary")
        or result.get("raw")
        or json.dumps(result, ensure_ascii=False)
    )

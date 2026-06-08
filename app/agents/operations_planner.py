"""Plan-Execute-Replan pattern for Operations Agent."""

import json
import re
from typing import Any

from app.agents.trace import StepTimer, add_step
from app.prompts.templates import OPERATIONS_PLAN_PROMPT, OPERATIONS_REPLAN_PROMPT, OPERATIONS_SYSTEM
from app.services.llm import get_llm
from app.tools.restaurant_tools import query_daily_revenue, query_hot_dishes, query_inventory

TOOL_MAP = {
    "query_daily_revenue": query_daily_revenue,
    "query_hot_dishes": query_hot_dishes,
    "query_inventory": query_inventory,
}


def _parse_json(text: str) -> dict[str, Any]:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass
    return {}


def _default_plan(user_input: str) -> list[str]:
    tools = ["query_daily_revenue", "query_hot_dishes", "query_inventory"]
    if any(k in user_input for k in ["库存", "采购", "食材"]):
        return ["query_inventory", "query_daily_revenue"]
    if any(k in user_input for k in ["热销", "菜品"]):
        return ["query_hot_dishes", "query_daily_revenue"]
    return tools


def run_plan_execute(user_input: str, trace_id: str = "") -> dict[str, Any]:
    """Plan → Execute tools → Replan (optional) → Synthesize report."""
    llm = get_llm()
    observations: dict[str, str] = {}

    with StepTimer("plan", "制定数据查询计划", agent="operations"):
        plan_raw = llm.chat(OPERATIONS_PLAN_PROMPT, user_input, trace_id=trace_id)
        plan_data = _parse_json(plan_raw)
        tool_names = plan_data.get("plan") or _default_plan(user_input)
        tool_names = [t for t in tool_names if t in TOOL_MAP][:4]
        if not tool_names:
            tool_names = _default_plan(user_input)
        add_step("plan", f"计划调用: {', '.join(tool_names)}", tools=tool_names)

    for name in tool_names:
        with StepTimer("execute", f"调用工具 {name}", tool=name):
            observations[name] = TOOL_MAP[name].invoke({})
            add_step("observe", f"{name} 返回数据", preview=observations[name][:120])

    with StepTimer("replan", "评估数据是否充分", agent="operations"):
        replan_input = f"用户问题: {user_input}\n已获取: {list(observations.keys())}"
        replan_raw = llm.chat(OPERATIONS_REPLAN_PROMPT, replan_input, trace_id=trace_id)
        replan = _parse_json(replan_raw)
        extra = replan.get("additional_tools") or []
        for name in extra:
            if name in TOOL_MAP and name not in observations:
                with StepTimer("execute", f"补充调用 {name}", tool=name):
                    observations[name] = TOOL_MAP[name].invoke({})
                    add_step("observe", f"补充 {name}", preview=observations[name][:120])

    tool_context = "\n".join(f"[{k}]\n{v}" for k, v in observations.items())
    with StepTimer("synthesize", "生成运营简报", agent="operations"):
        prompt = f"{OPERATIONS_SYSTEM}\n\n【工具查询结果】\n{tool_context}"
        reply = llm.chat(prompt, user_input or "生成今日门店运营简报", trace_id=trace_id)

    parsed = _parse_json(reply)
    parsed.setdefault("summary", reply)
    parsed["agent"] = "operations"
    parsed["mode"] = "plan-execute-replan"
    parsed["tool_data"] = observations
    parsed["plan_tools"] = list(observations.keys())
    return parsed

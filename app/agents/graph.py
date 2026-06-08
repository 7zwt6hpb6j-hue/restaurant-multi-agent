"""LangGraph multi-agent orchestration with routing, retry, session and trace."""

from typing import Annotated, Literal, TypedDict

from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages

from app.agents.agents import (
    ComplaintAgent,
    ConsultationAgent,
    KnowledgeAgent,
    OperationsAgent,
    extract_display_text,
)
from app.agents.trace import StepTimer, get_trace_steps, start_trace
from app.prompts.templates import ROUTER_SYSTEM
from app.services.cache import get_cache
from app.services.llm import get_llm
from app.services.session import get_session_service
from app.utils.logging import log_agent_route, logger

consultation_agent = ConsultationAgent()
knowledge_agent = KnowledgeAgent()
operations_agent = OperationsAgent()
complaint_agent = ComplaintAgent()

AGENT_MAP = {
    "consultation": consultation_agent,
    "knowledge": knowledge_agent,
    "operations": operations_agent,
    "complaint": complaint_agent,
}


class AgentState(TypedDict):
    messages: Annotated[list, add_messages]
    user_input: str
    route: str
    result: dict
    trace_id: str
    session_id: str
    history_context: str
    retry_count: int
    error: str
    steps: list


def route_intent(state: AgentState) -> AgentState:
    user_input = state["user_input"]
    trace_id = state.get("trace_id", "")

    with StepTimer("route", "意图识别与 Agent 路由"):
        keyword_rules = {
            "complaint": ["投诉", "差评", "退款", "异物", "难吃", "态度"],
            "operations": ["营业额", "热销", "采购", "库存", "简报", "统计", "损耗"],
            "knowledge": ["配方", "制作", "规范", "制度", "会员规则", "后厨"],
        }
        for route, keywords in keyword_rules.items():
            if any(k in user_input for k in keywords):
                state["route"] = route
                log_agent_route(route, "keyword", trace_id)
                return state

        llm = get_llm()
        route = llm.chat(ROUTER_SYSTEM, user_input, trace_id=trace_id).strip().lower()
        for key in AGENT_MAP:
            if key in route:
                state["route"] = key
                log_agent_route(key, "llm_router", trace_id)
                return state

        state["route"] = "consultation"
        log_agent_route("consultation", "default", trace_id)
    return state


def run_agent(state: AgentState) -> AgentState:
    route = state.get("route", "consultation")
    agent = AGENT_MAP.get(route, consultation_agent)
    trace_id = state.get("trace_id", "")
    retry = state.get("retry_count", 0)
    history_context = state.get("history_context", "")

    try:
        with StepTimer("agent", f"执行 {route} Agent", agent=route):
            result = agent.run(state["user_input"], trace_id=trace_id, history_context=history_context)
        state["result"] = result
        state["error"] = ""
    except Exception as exc:
        logger.bind(trace_id=trace_id).error(f"Agent {route} failed: {exc}")
        state["error"] = str(exc)
        state["retry_count"] = retry + 1
        if retry < 2:
            state["route"] = route
        else:
            state["result"] = {
                "agent": route,
                "reply": "系统繁忙，请稍后重试或联系人工客服。",
                "fallback": True,
            }
    state["steps"] = get_trace_steps()
    return state


def cache_lookup(state: AgentState) -> AgentState:
    if state.get("history_context"):
        return state
    cache = get_cache()
    cached = cache.get_qa_cache(state["user_input"])
    if cached:
        state["result"] = cached
        state["route"] = "cached"
    return state


def cache_store(state: AgentState) -> AgentState:
    if state.get("route") != "cached" and state.get("result") and not state.get("error"):
        if not state.get("history_context"):
            get_cache().set_qa_cache(state["user_input"], state["result"])
    return state


def should_retry(state: AgentState) -> Literal["retry", "finish"]:
    if state.get("error") and state.get("retry_count", 0) <= 2:
        return "retry"
    return "finish"


def build_agent_graph():
    graph = StateGraph(AgentState)

    graph.add_node("cache_lookup", cache_lookup)
    graph.add_node("router", route_intent)
    graph.add_node("execute", run_agent)
    graph.add_node("cache_store", cache_store)

    graph.set_entry_point("cache_lookup")

    def after_cache(state: AgentState) -> Literal["cached", "route"]:
        return "cached" if state.get("route") == "cached" else "route"

    graph.add_conditional_edges("cache_lookup", after_cache, {"cached": "cache_store", "route": "router"})
    graph.add_edge("router", "execute")
    graph.add_conditional_edges("execute", should_retry, {"retry": "execute", "finish": "cache_store"})
    graph.add_edge("cache_store", END)

    return graph.compile()


_agent_graph = None


def get_agent_graph():
    global _agent_graph
    if _agent_graph is None:
        _agent_graph = build_agent_graph()
    return _agent_graph


def run_multi_agent(
    user_input: str,
    trace_id: str = "",
    session_id: str = "",
    specified_agent: str | None = None,
) -> dict:
    start_trace()
    sessions = get_session_service()
    history_context = sessions.format_context(session_id) if session_id else ""

    initial_state = {
        "messages": [],
        "user_input": user_input,
        "route": "",
        "result": {},
        "trace_id": trace_id,
        "session_id": session_id,
        "history_context": history_context,
        "retry_count": 0,
        "error": "",
        "steps": [],
    }

    if specified_agent and specified_agent in AGENT_MAP:
        with StepTimer("route", f"手动指定 Agent: {specified_agent}", agent=specified_agent):
            agent = AGENT_MAP[specified_agent]
            result = agent.run(user_input, trace_id=trace_id, history_context=history_context)
        steps = get_trace_steps()
        if session_id:
            sessions.append(session_id, "user", user_input)
            sessions.append(session_id, "assistant", extract_display_text(result))
        return {
            "trace_id": trace_id,
            "session_id": session_id,
            "route": specified_agent,
            "result": result,
            "steps": steps,
            "retry_count": 0,
        }

    graph = get_agent_graph()
    final_state = graph.invoke(initial_state)

    if session_id:
        sessions.append(session_id, "user", user_input)
        sessions.append(session_id, "assistant", extract_display_text(final_state.get("result", {})))

    return {
        "trace_id": trace_id,
        "session_id": session_id,
        "route": final_state.get("route"),
        "result": final_state.get("result", {}),
        "steps": final_state.get("steps") or get_trace_steps(),
        "retry_count": final_state.get("retry_count", 0),
    }

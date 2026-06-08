"""Unified chat endpoint with SSE streaming and execution trace."""

import json
from typing import AsyncGenerator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.agents.agents import extract_display_text
from app.agents.graph import run_multi_agent
from app.agents.trace import start_trace
from app.api.schemas import ChatRequest, ChatResponse
from app.services.session import get_session_service
from app.utils.logging import new_trace_id, trace_span

router = APIRouter(prefix="/api/v1/chat", tags=["Chat"])


def _ensure_session(session_id: str | None) -> str:
    sessions = get_session_service()
    return session_id or sessions.new_session_id()


def _sse_event(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _stream_chat(request: ChatRequest, trace_id: str, session_id: str) -> AsyncGenerator[str, None]:
    start_trace()
    yield _sse_event("meta", {"trace_id": trace_id, "session_id": session_id, "status": "routing"})

    data = run_multi_agent(
        request.query,
        trace_id=trace_id,
        session_id=session_id,
        specified_agent=request.agent,
    )

    yield _sse_event("route", {"route": data.get("route"), "steps": data.get("steps", [])})

    text = extract_display_text(data.get("result", {}))
    chunk_size = 2
    for i in range(0, len(text), chunk_size):
        yield _sse_event("token", {"content": text[i : i + chunk_size]})

    yield _sse_event("done", {"trace_id": trace_id, "session_id": session_id, "data": data})


@router.post("", response_model=ChatResponse, summary="智能对话（多Agent自动路由）")
async def chat(request: ChatRequest):
    trace_id = new_trace_id()
    session_id = _ensure_session(request.session_id)
    with trace_span("chat", query=request.query[:50], trace_id=trace_id):
        data = run_multi_agent(
            request.query,
            trace_id=trace_id,
            session_id=session_id,
            specified_agent=request.agent,
        )
    return ChatResponse(trace_id=trace_id, data={**data, "session_id": session_id})


@router.post("/stream", summary="SSE 流式对话（含 Agent 执行轨迹）")
async def chat_stream(request: ChatRequest):
    trace_id = new_trace_id()
    session_id = _ensure_session(request.session_id)
    return StreamingResponse(
        _stream_chat(request, trace_id, session_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )

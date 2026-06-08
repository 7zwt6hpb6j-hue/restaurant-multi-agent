"""Structured logging with LLM / Agent / RAG trace points."""

import sys
import time
from contextlib import contextmanager
from typing import Any, Generator
from uuid import uuid4

from loguru import logger

from app.config import get_settings


def _patch_trace_id(record: dict) -> None:
    record["extra"].setdefault("trace_id", "-")


def setup_logging() -> None:
    settings = get_settings()
    logger.remove()
    log_format = (
        "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{extra[trace_id]}</cyan> | "
        "<level>{message}</level>"
    )
    logger.configure(patcher=_patch_trace_id)
    logger.add(sys.stdout, level=settings.log_level, format=log_format)
    logger.add(
        "logs/app_{time:YYYY-MM-DD}.log",
        rotation="00:00",
        retention="30 days",
        level=settings.log_level,
        encoding="utf-8",
        format=log_format,
    )


def new_trace_id() -> str:
    return uuid4().hex[:12]


@contextmanager
def trace_span(name: str, **kwargs: Any) -> Generator[str, None, None]:
    trace_id = kwargs.pop("trace_id", new_trace_id())
    start = time.perf_counter()
    bound = logger.bind(trace_id=trace_id)
    bound.info(f"[START] {name} | {kwargs}")
    try:
        yield trace_id
        elapsed_ms = (time.perf_counter() - start) * 1000
        bound.info(f"[END] {name} | elapsed_ms={elapsed_ms:.1f}")
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - start) * 1000
        bound.error(f"[FAIL] {name} | elapsed_ms={elapsed_ms:.1f} | error={exc}")
        raise


def log_llm_call(model: str, prompt_tokens: int, latency_ms: float, trace_id: str) -> None:
    logger.bind(trace_id=trace_id).info(
        f"LLM_CALL model={model} prompt_tokens={prompt_tokens} latency_ms={latency_ms:.1f}"
    )


def log_agent_route(agent_name: str, intent: str, trace_id: str) -> None:
    logger.bind(trace_id=trace_id).info(f"AGENT_ROUTE agent={agent_name} intent={intent}")


def log_rag_hit(query: str, hits: list[dict], trace_id: str) -> None:
    logger.bind(trace_id=trace_id).info(
        f"RAG_RETRIEVE query={query[:80]} hits={len(hits)} "
        f"scores={[round(h.get('score', 0), 3) for h in hits]}"
    )

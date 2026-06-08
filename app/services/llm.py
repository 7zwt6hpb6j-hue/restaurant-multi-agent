"""LLM service with retry and fallback model switching."""

import time
from typing import Optional

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import Settings, get_settings
from app.utils.logging import log_llm_call


class LLMService:
    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self._primary = self._build_client(self.settings.llm_model)
        self._backup = self._build_client(self.settings.llm_backup_model)

    def _build_client(self, model: str) -> ChatOpenAI:
        return ChatOpenAI(
            api_key=self.settings.llm_api_key or "sk-placeholder",
            base_url=self.settings.llm_base_url,
            model=model,
            temperature=0.3,
            timeout=self.settings.llm_timeout,
            max_retries=0,
        )

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
    def invoke(
        self,
        messages: list[BaseMessage],
        trace_id: str = "",
        use_backup: bool = False,
    ) -> str:
        if not self.settings.llm_api_key or self.settings.llm_api_key == "your_api_key_here":
            user_msg = next((m.content for m in reversed(messages) if m.type == "human"), "")
            return self._mock_response(user_msg)

        client = self._backup if use_backup else self._primary
        model_name = self.settings.llm_backup_model if use_backup else self.settings.llm_model
        start = time.perf_counter()
        try:
            response = client.invoke(messages)
            content = response.content if isinstance(response.content, str) else str(response.content)
            latency_ms = (time.perf_counter() - start) * 1000
            log_llm_call(model_name, sum(len(m.content) for m in messages), latency_ms, trace_id)
            return content
        except Exception:
            if not use_backup:
                return self.invoke(messages, trace_id=trace_id, use_backup=True)
            raise

    @staticmethod
    def _mock_response(user_input: str) -> str:
        if any(k in user_input for k in ["投诉", "差评", "异物"]):
            return (
                '{"category":"food_safety","severity":"critical","summary":"食安类投诉需优先处理",'
                '"action":"全额退款并店长回访","escalate":true}'
            )
        if any(k in user_input for k in ["营业额", "简报", "热销"]):
            return (
                '{"summary":"今日营业额12860.50元，订单186单。",'
                '"highlights":["招牌红烧肉","宫保鸡丁"],'
                '"alerts":["时令蔬菜库存偏低"],'
                '"purchase_suggestions":["鸡胸肉","时令蔬菜"]}'
            )
        if any(k in user_input for k in ["配方", "制作", "规范"]):
            return '{"answer":"请参照知识库：招牌红烧肉默认不辣，焖煮90分钟。","sources":["signature_pork.md"],"confidence":"high"}'
        return (
            '{"reply":"您好，欢迎光临味享轩！营业时间为10:30-21:30，当前午市套餐8.8折。",'
            '"intent":"business","need_human":false}'
        )

    def chat(self, system_prompt: str, user_input: str, trace_id: str = "") -> str:
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_input)]
        return self.invoke(messages, trace_id=trace_id)

    def stream_chat(self, system_prompt: str, user_input: str, trace_id: str = ""):
        """Yield token chunks for SSE streaming."""
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_input)]

        if not self.settings.llm_api_key or self.settings.llm_api_key == "your_api_key_here":
            text = self._mock_response(user_input)
            yield text
            return

        client = self._primary
        try:
            for chunk in client.stream(messages):
                if chunk.content:
                    yield chunk.content if isinstance(chunk.content, str) else str(chunk.content)
        except Exception:
            yield self.invoke(messages, trace_id=trace_id, use_backup=True)


_llm: Optional[LLMService] = None


def get_llm() -> LLMService:
    global _llm
    if _llm is None:
        _llm = LLMService()
    return _llm

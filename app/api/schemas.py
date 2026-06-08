"""Pydantic request/response schemas."""

from typing import Any, Optional

from pydantic import BaseModel, Field


class BaseResponse(BaseModel):
    code: int = 0
    message: str = "success"
    trace_id: str = ""


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000, description="用户问题")
    store_id: Optional[str] = Field(None, description="门店ID")
    agent: Optional[str] = Field(None, description="指定Agent: consultation/knowledge/operations/complaint")
    session_id: Optional[str] = Field(None, description="会话ID，用于多轮对话")


class ChatResponse(BaseResponse):
    data: dict[str, Any] = Field(default_factory=dict)


class RAGIngestRequest(BaseModel):
    data_dir: str = Field(default="data/knowledge", description="知识库目录")


class RAGQueryRequest(BaseModel):
    query: str = Field(..., min_length=1)
    category: Optional[str] = None
    top_k: int = Field(default=5, ge=1, le=20)


class RAGQueryResponse(BaseResponse):
    data: dict[str, Any] = Field(default_factory=dict)


class OperationsReportRequest(BaseModel):
    store_id: Optional[str] = None
    biz_date: Optional[str] = None


class ComplaintReviewRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=5000)
    source: str = Field(default="online")


class ComplaintReviewResponse(BaseResponse):
    data: dict[str, Any] = Field(default_factory=dict)


class ReservationRequest(BaseModel):
    customer_name: str
    phone: str
    party_size: int = Field(default=2, ge=1, le=20)
    reserve_time: str = Field(..., description="YYYY-MM-DD HH:MM")

"""RAG knowledge base API."""

from fastapi import APIRouter

from app.api.schemas import RAGIngestRequest, RAGQueryRequest, RAGQueryResponse
from app.rag import ingest_knowledge_base, rag_query
from app.rag.vector_store import get_vector_store
from app.utils.logging import new_trace_id, trace_span

router = APIRouter(prefix="/api/v1/rag", tags=["RAG"])


@router.post("/ingest", summary="导入知识库文档")
async def ingest(request: RAGIngestRequest):
    trace_id = new_trace_id()
    with trace_span("rag_ingest", dir=request.data_dir, trace_id=trace_id):
        stats = ingest_knowledge_base(request.data_dir)
    return {"code": 0, "message": "success", "trace_id": trace_id, "data": stats}


@router.post("/query", response_model=RAGQueryResponse, summary="RAG 检索问答")
async def query(request: RAGQueryRequest):
    trace_id = new_trace_id()
    with trace_span("rag_query", query=request.query[:50], trace_id=trace_id):
        data = rag_query(request.query, category=request.category, trace_id=trace_id)
    return RAGQueryResponse(trace_id=trace_id, data=data)


@router.get("/stats", summary="知识库统计")
async def stats():
    store = get_vector_store()
    return {"code": 0, "data": {"document_count": store.document_count}}


@router.get("/eval", summary="RAG 检索评测 Hit@5")
async def eval_rag_endpoint():
    from scripts.eval_rag import eval_rag

    result = eval_rag(top_k=5)
    return {"code": 0, "data": result}

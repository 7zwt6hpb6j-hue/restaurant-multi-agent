"""Complaint review API."""

from fastapi import APIRouter, HTTPException

from app.agents.agents import ComplaintAgent
from app.api.schemas import ComplaintReviewRequest, ComplaintReviewResponse
from app.services.sensitive_filter import get_sensitive_filter
from app.tools.restaurant_tools import _get_session
from app.utils.logging import new_trace_id, trace_span

router = APIRouter(prefix="/api/v1/complaints", tags=["Complaints"])


@router.post("/review", response_model=ComplaintReviewResponse, summary="客诉审核（客诉Agent）")
async def review_complaint(request: ComplaintReviewRequest):
    trace_id = new_trace_id()
    sensitive = get_sensitive_filter()
    blocked, words = sensitive.check(request.content)
    if blocked:
        raise HTTPException(status_code=400, detail={"message": "内容含违规话术", "words": words})

    with trace_span("complaint_review", trace_id=trace_id):
        result = ComplaintAgent().run(request.content, trace_id=trace_id)

    session = _get_session()
    if session is None:
        result["complaint_id"] = 0
        result["demo_mode"] = True
        return ComplaintReviewResponse(trace_id=trace_id, data=result)

    try:
        from app.db.models import ComplaintRecord

        record = ComplaintRecord(
            store_id="store_001",
            source=request.source,
            content=request.content,
            severity=result.get("severity", "low"),
            ai_summary=result.get("summary", ""),
            status="escalated" if result.get("escalate") else "reviewing",
        )
        session.add(record)
        session.commit()
        result["complaint_id"] = record.id
    finally:
        session.close()

    return ComplaintReviewResponse(trace_id=trace_id, data=result)


@router.get("/list", summary="客诉列表（分页）")
async def list_complaints(page: int = 1, page_size: int = 10, severity: str | None = None):
    session = _get_session()
    if session is None:
        return {"code": 0, "data": {"total": 0, "page": page, "page_size": page_size, "items": []}}
    try:
        from app.db.models import ComplaintRecord

        q = session.query(ComplaintRecord)
        if severity:
            q = q.filter_by(severity=severity)
        total = q.count()
        rows = q.order_by(ComplaintRecord.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
        items = [
            {
                "id": r.id,
                "content": r.content,
                "severity": r.severity,
                "status": r.status,
                "source": r.source,
                "ai_summary": r.ai_summary,
            }
            for r in rows
        ]
        return {"code": 0, "data": {"total": total, "page": page, "page_size": page_size, "items": items}}
    finally:
        session.close()

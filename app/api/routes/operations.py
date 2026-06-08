"""Operations and business tool APIs."""

from fastapi import APIRouter

from app.agents.agents import OperationsAgent
from app.api.schemas import OperationsReportRequest, ReservationRequest
from app.tools.restaurant_tools import (
    create_reservation,
    query_daily_revenue,
    query_hot_dishes,
    query_inventory,
)
from app.utils.logging import new_trace_id, trace_span

router = APIRouter(prefix="/api/v1/operations", tags=["Operations"])


@router.get("/revenue", summary="查询门店营业额")
async def revenue(store_id: str | None = None, biz_date: str | None = None):
    data = query_daily_revenue.invoke({"store_id": store_id, "biz_date": biz_date})
    return {"code": 0, "data": data}


@router.get("/hot-dishes", summary="查询热销菜品")
async def hot_dishes(store_id: str | None = None, biz_date: str | None = None, top_n: int = 5):
    data = query_hot_dishes.invoke({"store_id": store_id, "biz_date": biz_date, "top_n": top_n})
    return {"code": 0, "data": data}


@router.get("/inventory", summary="查询库存及采购预警")
async def inventory(store_id: str | None = None):
    data = query_inventory.invoke({"store_id": store_id})
    return {"code": 0, "data": data}


@router.post("/report", summary="生成运营简报（运营Agent）")
async def daily_report(request: OperationsReportRequest):
    trace_id = new_trace_id()
    query = f"生成门店 {request.store_id or '当前门店'} {request.biz_date or '今日'} 运营简报"
    with trace_span("operations_report", trace_id=trace_id):
        result = OperationsAgent().run(query, trace_id=trace_id)
    return {"code": 0, "trace_id": trace_id, "data": result}


@router.post("/reservation", summary="预约订位")
async def reservation(request: ReservationRequest):
    data = create_reservation.invoke(request.model_dump())
    return {"code": 0, "data": data}

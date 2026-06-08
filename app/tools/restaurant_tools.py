"""Function calling tools for restaurant operations."""

import json
from datetime import datetime

from langchain_core.tools import tool

from app.config import get_settings


def _get_session():
    try:
        from app.db.models import get_session_factory

        return get_session_factory()()
    except Exception:
        return None


def _mock_inventory() -> str:
    data = [
        {"ingredient": "猪五花", "quantity": 12.5, "unit": "kg", "warn_threshold": 8, "need_purchase": False},
        {"ingredient": "鸡胸肉", "quantity": 6.0, "unit": "kg", "warn_threshold": 10, "need_purchase": True},
        {"ingredient": "时令蔬菜", "quantity": 3.2, "unit": "kg", "warn_threshold": 5, "need_purchase": True},
    ]
    return json.dumps(data, ensure_ascii=False)


def _mock_revenue(store_id: str, date: str) -> str:
    return json.dumps(
        {"store_id": store_id, "biz_date": date, "total_amount": 12860.50, "order_count": 186},
        ensure_ascii=False,
    )


def _mock_hot_dishes() -> str:
    data = [
        {"dish_name": "招牌红烧肉", "sales_count": 68, "sales_amount": 4896.0},
        {"dish_name": "宫保鸡丁", "sales_count": 52, "sales_amount": 2496.0},
        {"dish_name": "清炒时蔬", "sales_count": 45, "sales_amount": 1350.0},
    ]
    return json.dumps(data, ensure_ascii=False)


@tool
def query_inventory(store_id: str | None = None) -> str:
    """查询门店食材库存及预警项。参数 store_id 可选，默认当前门店。"""
    sid = store_id or get_settings().store_id
    session = _get_session()
    if session is None:
        return _mock_inventory()
    try:
        from app.db.models import InventoryItem

        items = session.query(InventoryItem).filter_by(store_id=sid).all()
        if not items:
            return _mock_inventory()
        result = []
        for item in items:
            low = float(item.quantity) <= float(item.warn_threshold)
            result.append(
                {
                    "ingredient": item.ingredient_name,
                    "quantity": float(item.quantity),
                    "unit": item.unit,
                    "warn_threshold": float(item.warn_threshold),
                    "need_purchase": low,
                }
            )
        return json.dumps(result, ensure_ascii=False)
    except Exception:
        return _mock_inventory()
    finally:
        session.close()


@tool
def query_daily_revenue(store_id: str | None = None, biz_date: str | None = None) -> str:
    """查询门店指定日期营业额与订单量。"""
    sid = store_id or get_settings().store_id
    date = biz_date or datetime.utcnow().strftime("%Y-%m-%d")
    session = _get_session()
    if session is None:
        return _mock_revenue(sid, date)
    try:
        from app.db.models import StoreRevenue

        row = session.query(StoreRevenue).filter_by(store_id=sid, biz_date=date).first()
        if not row:
            return _mock_revenue(sid, date)
        return json.dumps(
            {
                "store_id": sid,
                "biz_date": row.biz_date,
                "total_amount": float(row.total_amount),
                "order_count": row.order_count,
            },
            ensure_ascii=False,
        )
    except Exception:
        return _mock_revenue(sid, date)
    finally:
        session.close()


@tool
def query_hot_dishes(store_id: str | None = None, biz_date: str | None = None, top_n: int = 5) -> str:
    """查询门店热销菜品排行。"""
    sid = store_id or get_settings().store_id
    date = biz_date or datetime.utcnow().strftime("%Y-%m-%d")
    session = _get_session()
    if session is None:
        return _mock_hot_dishes()
    try:
        from app.db.models import HotDishStat

        rows = (
            session.query(HotDishStat)
            .filter_by(store_id=sid, biz_date=date)
            .order_by(HotDishStat.sales_count.desc())
            .limit(top_n)
            .all()
        )
        if not rows:
            return _mock_hot_dishes()
        data = [
            {"dish_name": r.dish_name, "sales_count": r.sales_count, "sales_amount": float(r.sales_amount)}
            for r in rows
        ]
        return json.dumps(data, ensure_ascii=False)
    except Exception:
        return _mock_hot_dishes()
    finally:
        session.close()


@tool
def create_reservation(
    customer_name: str,
    phone: str,
    party_size: int,
    reserve_time: str,
    store_id: str | None = None,
) -> str:
    """创建门店订位预约。reserve_time 格式：YYYY-MM-DD HH:MM"""
    sid = store_id or get_settings().store_id
    session = _get_session()
    if session is None:
        return json.dumps(
            {"status": "confirmed", "reservation_id": 10001, "message": "订位成功（演示模式）"},
            ensure_ascii=False,
        )
    try:
        from app.db.models import ReservationRecord

        record = ReservationRecord(
            store_id=sid,
            customer_name=customer_name,
            phone=phone,
            party_size=party_size,
            reserve_time=datetime.strptime(reserve_time, "%Y-%m-%d %H:%M"),
        )
        session.add(record)
        session.commit()
        return json.dumps(
            {"status": "confirmed", "reservation_id": record.id, "message": "订位成功"},
            ensure_ascii=False,
        )
    except Exception as exc:
        return json.dumps({"status": "failed", "message": str(exc)}, ensure_ascii=False)
    finally:
        session.close()


ALL_TOOLS = [query_inventory, query_daily_revenue, query_hot_dishes, create_reservation]

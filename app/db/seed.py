"""Full demo data seeding for all business tables and RAG knowledge base."""

from datetime import datetime, timedelta
from decimal import Decimal

from app.config import get_settings
from app.db.models import (
    ComplaintRecord,
    HotDishStat,
    InventoryItem,
    ReservationRecord,
    StoreRevenue,
    get_session_factory,
    init_db,
)
from app.rag import ingest_knowledge_base


def clear_store_data(session, store_id: str) -> None:
    for model in (ComplaintRecord, ReservationRecord, HotDishStat, InventoryItem, StoreRevenue):
        session.query(model).filter_by(store_id=store_id).delete()
    session.commit()


def seed_demo_data(store_id: str = "store_001", force: bool = False) -> dict:
    """Populate MySQL with demo data covering all features."""
    init_db()
    session = get_session_factory()()
    stats = {"store_id": store_id, "tables": {}}

    try:
        has_data = session.query(StoreRevenue).filter_by(store_id=store_id).first()
        if has_data and not force:
            return {"skipped": True, "message": "数据已存在，使用 force=True 可重新填充"}

        if force and has_data:
            clear_store_data(session, store_id)

        today = datetime.now().date()

        # 近 7 天营业额
        revenue_rows = []
        for i in range(7):
            d = today - timedelta(days=i)
            revenue_rows.append(
                StoreRevenue(
                    store_id=store_id,
                    biz_date=d.strftime("%Y-%m-%d"),
                    total_amount=Decimal(str(11000 + i * 380 + (6 - i) * 120)),
                    order_count=160 + i * 5,
                )
            )
        session.add_all(revenue_rows)
        stats["tables"]["store_revenue"] = len(revenue_rows)

        # 今日热销菜 TOP8
        today_str = today.strftime("%Y-%m-%d")
        hot_dishes = [
            ("招牌红烧肉", 68, Decimal("4896.00")),
            ("宫保鸡丁", 52, Decimal("2496.00")),
            ("清炒时蔬", 45, Decimal("1350.00")),
            ("酸菜鱼", 38, Decimal("3040.00")),
            ("麻婆豆腐", 35, Decimal("1050.00")),
            ("扬州炒饭", 30, Decimal("900.00")),
            ("蒜蓉西兰花", 28, Decimal("840.00")),
            ("冰糖雪梨", 22, Decimal("440.00")),
        ]
        for name, count, amount in hot_dishes:
            session.add(
                HotDishStat(
                    store_id=store_id,
                    biz_date=today_str,
                    dish_name=name,
                    sales_count=count,
                    sales_amount=amount,
                )
            )
        stats["tables"]["hot_dish_stat"] = len(hot_dishes)

        # 库存（含预警项）
        inventory = [
            ("猪五花", Decimal("12.5"), "kg", Decimal("8")),
            ("鸡胸肉", Decimal("6.0"), "kg", Decimal("10")),
            ("鲈鱼", Decimal("4.5"), "kg", Decimal("6")),
            ("时令蔬菜", Decimal("3.2"), "kg", Decimal("5")),
            ("豆腐", Decimal("8.0"), "块", Decimal("15")),
            ("大米", Decimal("25.0"), "kg", Decimal("10")),
            ("食用油", Decimal("2.1"), "L", Decimal("5")),
            ("生抽", Decimal("1.5"), "L", Decimal("3")),
        ]
        for name, qty, unit, threshold in inventory:
            session.add(
                InventoryItem(
                    store_id=store_id,
                    ingredient_name=name,
                    quantity=qty,
                    unit=unit,
                    warn_threshold=threshold,
                )
            )
        stats["tables"]["inventory_item"] = len(inventory)

        # 客诉记录（多状态、多来源）
        complaints = [
            ("外卖配送超时30分钟，汤洒了一半", "medium", "reviewing", "meituan", "配送超时导致汤品洒漏"),
            ("菜品偏咸，希望改进口味", "low", "resolved", "dianping", "口味偏咸，已赠券安抚"),
            ("发现异物，要求退款并道歉", "critical", "escalated", "meituan", "食安类投诉，需店长回访"),
            ("服务员态度冷淡，结账时爱答不理", "high", "reviewing", "online", "服务态度问题"),
            ("套餐标注8.8折但结账未优惠", "medium", "pending", "wechat", "优惠活动未生效"),
            ("红烧肉份量太少，与图片不符", "low", "resolved", "eleme", "份量争议已解释"),
        ]
        for i, (content, severity, status, source, summary) in enumerate(complaints):
            session.add(
                ComplaintRecord(
                    store_id=store_id,
                    content=content,
                    severity=severity,
                    status=status,
                    source=source,
                    ai_summary=summary,
                    created_at=datetime.now() - timedelta(hours=i * 4),
                )
            )
        stats["tables"]["complaint_record"] = len(complaints)

        # 订位预约
        reservations = [
            ("张先生", "13800001111", 4, datetime.now() + timedelta(hours=3)),
            ("李女士", "13900002222", 2, datetime.now() + timedelta(days=1, hours=2)),
            ("王总", "13700003333", 8, datetime.now() + timedelta(days=2, hours=1)),
            ("陈小姐", "13600004444", 3, datetime.now() + timedelta(days=1, hours=5)),
        ]
        for name, phone, size, rt in reservations:
            session.add(
                ReservationRecord(
                    store_id=store_id,
                    customer_name=name,
                    phone=phone,
                    party_size=size,
                    reserve_time=rt,
                    status="confirmed",
                )
            )
        stats["tables"]["reservation_record"] = len(reservations)

        session.commit()
        stats["skipped"] = False
        return stats
    finally:
        session.close()


def seed_knowledge_base(data_dir: str = "data/knowledge", reset: bool = True) -> dict:
    return ingest_knowledge_base(data_dir, reset=reset)


def seed_all(store_id: str | None = None, force: bool = True) -> dict:
    settings = get_settings()
    sid = store_id or settings.store_id
    db_stats = seed_demo_data(store_id=sid, force=force)
    rag_stats = seed_knowledge_base()
    return {"database": db_stats, "knowledge": rag_stats}

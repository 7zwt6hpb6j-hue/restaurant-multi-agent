"""MySQL models and session management."""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Column, DateTime, Enum, Integer, Numeric, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


class StoreRevenue(Base):
    __tablename__ = "store_revenue"

    id = Column(Integer, primary_key=True, autoincrement=True)
    store_id = Column(String(32), nullable=False, index=True)
    biz_date = Column(String(10), nullable=False)
    total_amount = Column(Numeric(12, 2), default=0)
    order_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)


class HotDishStat(Base):
    __tablename__ = "hot_dish_stat"

    id = Column(Integer, primary_key=True, autoincrement=True)
    store_id = Column(String(32), nullable=False, index=True)
    biz_date = Column(String(10), nullable=False)
    dish_name = Column(String(64), nullable=False)
    sales_count = Column(Integer, default=0)
    sales_amount = Column(Numeric(12, 2), default=0)


class InventoryItem(Base):
    __tablename__ = "inventory_item"

    id = Column(Integer, primary_key=True, autoincrement=True)
    store_id = Column(String(32), nullable=False, index=True)
    ingredient_name = Column(String(64), nullable=False)
    quantity = Column(Numeric(10, 2), default=0)
    unit = Column(String(16), default="kg")
    warn_threshold = Column(Numeric(10, 2), default=5)


class ComplaintRecord(Base):
    __tablename__ = "complaint_record"

    id = Column(Integer, primary_key=True, autoincrement=True)
    store_id = Column(String(32), nullable=False, index=True)
    source = Column(String(32), default="online")
    content = Column(Text, nullable=False)
    severity = Column(Enum("low", "medium", "high", "critical", name="severity_enum"), default="low")
    status = Column(Enum("pending", "reviewing", "resolved", "escalated", name="status_enum"), default="pending")
    ai_summary = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)


class ReservationRecord(Base):
    __tablename__ = "reservation_record"

    id = Column(Integer, primary_key=True, autoincrement=True)
    store_id = Column(String(32), nullable=False, index=True)
    customer_name = Column(String(64), nullable=False)
    phone = Column(String(20), nullable=False)
    party_size = Column(Integer, default=2)
    reserve_time = Column(DateTime, nullable=False)
    status = Column(String(16), default="confirmed")


_engine = None
_SessionLocal: Optional[sessionmaker] = None


def get_engine():
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_engine(
            settings.mysql_url,
            pool_pre_ping=True,
            pool_recycle=3600,
            connect_args={"connect_timeout": 3},
        )
    return _engine


def get_session_factory() -> sessionmaker:
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)
    return _SessionLocal


def get_db() -> Session:
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def init_db() -> None:
    Base.metadata.create_all(bind=get_engine())


def seed_demo_data(store_id: str = "store_001", force: bool = False) -> None:
    from app.db.seed import seed_demo_data as _seed

    _seed(store_id=store_id, force=force)

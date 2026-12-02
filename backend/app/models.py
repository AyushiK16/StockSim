from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import Boolean, JSON, CheckConstraint, ForeignKey, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, UTCDateTime


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)


class Portfolio(Base):
    __tablename__ = "portfolios"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    cash_balance: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    currency: Mapped[str] = mapped_column(String(3), default="USD", server_default="USD")


class Stock(Base):
    __tablename__ = "stocks"
    __table_args__ = (
        CheckConstraint("current_price > 0", name="stock_price_positive"),
        CheckConstraint("previous_close > 0", name="previous_close_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    ticker: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(255))
    sector: Mapped[str] = mapped_column(String(100))
    current_price: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    previous_close: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    currency: Mapped[str] = mapped_column(String(3))
    exchange: Mapped[str] = mapped_column(String(30))
    data_source: Mapped[str] = mapped_column(String(20))
    quote_as_of: Mapped[datetime | None] = mapped_column(UTCDateTime())
    quote_fetched_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    simulation_step: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class Holding(Base):
    __tablename__ = "holdings"
    __table_args__ = (
        UniqueConstraint("portfolio_id", "stock_id"),
        CheckConstraint("quantity > 0", name="holding_quantity_positive"),
        CheckConstraint("average_price > 0", name="holding_cost_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"))
    stock_id: Mapped[int] = mapped_column(ForeignKey("stocks.id"))
    quantity: Mapped[int] = mapped_column(Integer)
    average_price: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    cost_basis: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("transaction_type IN ('BUY', 'SELL')", name="transaction_type"),
        CheckConstraint("quantity > 0", name="transaction_quantity_positive"),
        CheckConstraint("price > 0", name="transaction_price_positive"),
        CheckConstraint("total_amount > 0", name="transaction_total_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"))
    stock_id: Mapped[int] = mapped_column(ForeignKey("stocks.id"))
    transaction_type: Mapped[str] = mapped_column(String(4))
    quantity: Mapped[int] = mapped_column(Integer)
    price: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    realized_profit_loss: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    timestamp: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)


class PriceSnapshot(Base):
    __tablename__ = "price_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    stock_id: Mapped[int] = mapped_column(ForeignKey("stocks.id"), index=True)
    price: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    previous_close: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    timestamp: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, index=True)
    data_source: Mapped[str] = mapped_column(String(20))


class Watchlist(Base):
    __tablename__ = "watchlists"
    __table_args__ = (UniqueConstraint("user_id", "stock_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    stock_id: Mapped[int] = mapped_column(ForeignKey("stocks.id"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("transaction_type IN ('BUY', 'SELL')", name="order_transaction_type"),
        CheckConstraint("order_type IN ('MARKET', 'LIMIT')", name="order_type"),
        CheckConstraint("quantity > 0", name="order_quantity_positive"),
        CheckConstraint("status IN ('OPEN', 'FILLED', 'CANCELLED')", name="order_status"),
        CheckConstraint("order_type = 'LIMIT' OR status = 'FILLED'", name="market_order_filled"),
        CheckConstraint(
            "(order_type = 'LIMIT' AND limit_price IS NOT NULL AND limit_price > 0) OR "
            "(order_type = 'MARKET' AND limit_price IS NULL)", name="order_limit_price",
        ),
        CheckConstraint(
            "(status = 'FILLED' AND filled_price IS NOT NULL AND filled_price > 0 AND transaction_id IS NOT NULL "
            "AND filled_at IS NOT NULL) OR "
            "(status IN ('OPEN', 'CANCELLED') AND filled_price IS NULL "
            "AND transaction_id IS NULL AND filled_at IS NULL)", name="order_fill_state",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"), index=True)
    stock_id: Mapped[int] = mapped_column(ForeignKey("stocks.id"))
    transaction_type: Mapped[str] = mapped_column(String(4))
    order_type: Mapped[str] = mapped_column(String(6))
    quantity: Mapped[int] = mapped_column(Integer)
    limit_price: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    status: Mapped[str] = mapped_column(String(9), default="OPEN")
    filled_price: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    transaction_id: Mapped[int | None] = mapped_column(ForeignKey("transactions.id"), unique=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)
    filled_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class PortfolioSnapshot(Base):
    __tablename__ = "portfolio_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"), index=True)
    timestamp: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, index=True)
    cash_balance: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    holdings_value: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    total_value: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    data_sources: Mapped[list[str]] = mapped_column(JSON)


class LearningProgress(Base):
    __tablename__ = "learning_progress"
    __table_args__ = (UniqueConstraint("user_id", "lesson_id", name="uq_user_lesson"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    lesson_id: Mapped[str] = mapped_column(String(64), index=True)
    completed: Mapped[bool] = mapped_column(Boolean, default=True)
    completed_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)


class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    lesson_id: Mapped[str] = mapped_column(String(64), index=True)
    score: Mapped[int] = mapped_column(Integer)
    total_questions: Mapped[int] = mapped_column(Integer)
    submitted_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)

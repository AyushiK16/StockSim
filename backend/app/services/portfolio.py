from contextlib import contextmanager
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import MarketDataUnavailable
from app.models import Holding, Order, Portfolio, PortfolioSnapshot, Stock, Transaction, User, Watchlist
from app.services import market


ZERO = Decimal("0")
PRECISION = Decimal("0.0001")


def money(value: Decimal) -> Decimal:
    return value.quantize(PRECISION, rounding=ROUND_HALF_UP)


def holding_cost(holding: Holding) -> Decimal:
    # Older/manual holdings have only the rounded average; new trades keep exact cost.
    return holding.cost_basis if holding.cost_basis is not None else money(holding.quantity * holding.average_price)


@contextmanager
def serialized_write(db: Session):
    # Dependencies have already read the user. End that read transaction before
    # taking SQLite's write lock, then discard potentially stale identity data.
    if db.in_transaction():
        db.rollback()
    try:
        if db.get_bind().dialect.name == "sqlite":
            db.connection().exec_driver_sql("BEGIN IMMEDIATE")
        else:
            db.begin()
        db.expire_all()
        yield
        db.commit()
    except Exception:
        db.rollback()
        raise


def account(db: Session, user_id: int) -> Portfolio:
    return db.scalars(select(Portfolio).where(Portfolio.user_id == user_id)).one()


def reservations(db: Session, portfolio_id: int, exclude_order_id: int | None = None):
    orders = db.scalars(select(Order).where(
        Order.portfolio_id == portfolio_id, Order.status == "OPEN",
    )).all()
    cash = ZERO
    shares: dict[int, int] = {}
    for order in orders:
        if order.id == exclude_order_id:
            continue
        if order.transaction_type == "BUY":
            cash += order.quantity * order.limit_price
        else:
            shares[order.stock_id] = shares.get(order.stock_id, 0) + order.quantity
    return cash, shares


def valued_holdings(db: Session, portfolio_id: int) -> list[dict]:
    _, reserved_shares = reservations(db, portfolio_id)
    currency = db.get(Portfolio, portfolio_id).currency
    rows = db.execute(select(Holding, Stock).join(Stock, Holding.stock_id == Stock.id).where(
        Holding.portfolio_id == portfolio_id,
    ).order_by(Stock.ticker)).all()
    holdings = []
    for holding, stock in rows:
        if stock.currency != currency:
            raise MarketDataUnavailable(
                f"Cannot value '{stock.ticker}' in {currency}; currency conversion is not supported."
            )
        if stock.current_price is None or stock.current_price <= 0:
            raise MarketDataUnavailable(f"No current quote is available for '{stock.ticker}'.")
        invested = holding_cost(holding)
        current = money(holding.quantity * stock.current_price)
        reserved = reserved_shares.get(stock.id, 0)
        holdings.append({
            "stock_id": stock.id, "ticker": stock.ticker, "name": stock.name,
            "sector": stock.sector, "quantity": holding.quantity,
            "reserved_quantity": reserved, "available_quantity": holding.quantity - reserved,
            "average_price": holding.average_price, "current_price": stock.current_price,
            "previous_close": stock.previous_close, "invested_value": invested,
            "current_value": current, "profit_loss": current - invested,
            "currency": stock.currency, "data_source": stock.data_source,
        })
    return holdings


def record_snapshot(db: Session, portfolio: Portfolio) -> None:
    db.flush()
    holdings = valued_holdings(db, portfolio.id)
    holdings_value = sum((row["current_value"] for row in holdings), ZERO)
    db.add(PortfolioSnapshot(
        portfolio_id=portfolio.id, cash_balance=portfolio.cash_balance,
        holdings_value=holdings_value, total_value=portfolio.cash_balance + holdings_value,
        data_sources=sorted({row["data_source"] for row in holdings}) or ["simulated"],
    ))
    db.flush()


def get_portfolio(db: Session, user: User) -> dict:
    portfolio = account(db, user.id)
    holdings = valued_holdings(db, portfolio.id)
    reserved_cash, _ = reservations(db, portfolio.id)
    invested = sum((row["invested_value"] for row in holdings), ZERO)
    current = sum((row["current_value"] for row in holdings), ZERO)
    realized = sum((value or ZERO for value in db.scalars(select(Transaction.realized_profit_loss).where(
        Transaction.portfolio_id == portfolio.id,
    ))), ZERO)
    unrealized = current - invested
    return {
        "cash_balance": portfolio.cash_balance, "currency": portfolio.currency,
        "reserved_cash": reserved_cash, "available_cash": portfolio.cash_balance - reserved_cash,
        "invested_value": invested, "current_value": current,
        "total_value": portfolio.cash_balance + current, "realized_profit_loss": realized,
        "unrealized_profit_loss": unrealized, "total_profit_loss": realized + unrealized,
        "profit_loss_percentage": money(unrealized / invested * 100) if invested else ZERO,
        "holdings": holdings,
    }


def get_transactions(db: Session, user: User) -> list[dict]:
    rows = db.execute(select(Transaction, Stock.ticker).join(Stock).where(
        Transaction.portfolio_id == account(db, user.id).id,
    ).order_by(Transaction.timestamp.desc(), Transaction.id.desc())).all()
    return [{
        "id": trade.id, "ticker": ticker, "transaction_type": trade.transaction_type,
        "quantity": trade.quantity, "price": trade.price, "total_amount": trade.total_amount,
        "timestamp": trade.timestamp, "realized_profit_loss": trade.realized_profit_loss,
    } for trade, ticker in rows]


def get_history(db: Session, user: User) -> dict:
    portfolio = account(db, user.id)
    points = db.scalars(select(PortfolioSnapshot).where(
        PortfolioSnapshot.portfolio_id == portfolio.id,
    ).order_by(PortfolioSnapshot.timestamp, PortfolioSnapshot.id)).all()
    return {"currency": portfolio.currency, "points": [{
        "timestamp": point.timestamp, "cash_balance": point.cash_balance,
        "holdings_value": point.holdings_value, "total_value": point.total_value,
        "data_sources": point.data_sources,
    } for point in points]}


def get_watchlist(db: Session, user: User) -> list[dict]:
    tickers = db.scalars(select(Stock.ticker).join(Watchlist).where(
        Watchlist.user_id == user.id,
    ).order_by(Stock.ticker)).all()
    try:
        result = [market.get_quote(db, ticker) for ticker in tickers]
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise


def add_watchlist(db: Session, user: User, ticker: str) -> dict:
    user_id = user.id
    with serialized_write(db):
        quote = market.get_quote(db, ticker)
        entry = db.scalar(select(Watchlist).where(
            Watchlist.user_id == user_id, Watchlist.stock_id == quote["id"],
        ))
        if entry is None:
            db.add(Watchlist(user_id=user_id, stock_id=quote["id"]))
    return quote


def delete_watchlist(db: Session, user: User, ticker: str) -> None:
    user_id = user.id
    with serialized_write(db):
        stock = db.scalar(select(Stock).where(Stock.ticker == ticker.strip().upper()))
        if stock is None:
            return
        entry = db.scalar(select(Watchlist).where(
            Watchlist.user_id == user_id, Watchlist.stock_id == stock.id,
        ))
        if entry is not None:
            db.delete(entry)

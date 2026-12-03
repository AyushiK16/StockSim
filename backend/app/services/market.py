import json
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

import httpx
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.config import settings
from app.errors import MarketDataUnavailable, TickerNotFound
from app.models import PriceSnapshot, Stock, utc_now


SAMPLE_PRICES = Path(__file__).resolve().parents[3] / "data" / "prices.json"
PRICE_UNIT = Decimal("0.0001")


def _stock(db: Session, ticker: str) -> Stock:
    ticker = ticker.strip().upper()
    stock = db.scalar(select(Stock).where(Stock.ticker == ticker))
    if stock is None:
        raise TickerNotFound(f"Stock ticker '{ticker}' was not found.")
    return stock


def get_quote(db: Session, ticker: str) -> dict:
    stock = _stock(db, ticker)
    notice = None
    can_trade = stock.data_source in ("sample", "simulated")
    if settings.MARKET_MODE == "live":
        now = utc_now()
        cached = (
            stock.data_source in ("live", "delayed")
            and stock.quote_fetched_at is not None
            and (now - stock.quote_fetched_at).total_seconds() < settings.QUOTE_TTL_SECONDS
        )
        can_trade = bool(cached)
        if not cached and settings.FINNHUB_API_KEY:
            try:
                response = httpx.get(
                    "https://finnhub.io/api/v1/quote",
                    params={"symbol": stock.ticker},
                    headers={"X-Finnhub-Token": settings.FINNHUB_API_KEY},
                    timeout=5,
                )
                response.raise_for_status()
                data = json.loads(response.text, parse_float=Decimal)
                price = Decimal(str(data["c"])).quantize(PRICE_UNIT, rounding=ROUND_HALF_UP)
                previous_close = Decimal(str(data["pc"])).quantize(PRICE_UNIT, rounding=ROUND_HALF_UP)
                if not all(value.is_finite() and 0 < value < Decimal("10000000000") for value in (price, previous_close)):
                    raise ValueError("Provider returned invalid prices")
                timestamp = int(data["t"])
                if timestamp <= 0:
                    raise ValueError("Provider did not supply a quote time")
                as_of = datetime.fromtimestamp(timestamp, tz=timezone.utc)
                stock.current_price = price
                stock.previous_close = previous_close
                stock.data_source = "delayed"
                stock.quote_as_of = as_of
                stock.quote_fetched_at = now
                point = db.scalar(select(PriceSnapshot).where(
                    PriceSnapshot.stock_id == stock.id,
                    PriceSnapshot.timestamp == as_of,
                    PriceSnapshot.data_source == "delayed",
                ))
                if point is None:
                    point = PriceSnapshot(stock_id=stock.id, timestamp=as_of, data_source="delayed")
                    db.add(point)
                point.price = stock.current_price
                point.previous_close = stock.previous_close
                db.flush()
                can_trade = True
            except (httpx.HTTPError, ValueError, KeyError, TypeError, InvalidOperation, OverflowError):
                notice = "Finnhub is unavailable or returned an invalid quote. Showing the last stored price; trading is disabled for this quote."
        elif not cached:
            notice = "Set FINNHUB_API_KEY for provider quotes, or MARKET_MODE=mock for virtual demo trading. Showing stored prices; trading is disabled."
        if can_trade:
            notice = "Finnhub quote; labelled delayed because real-time delivery is not guaranteed. Virtual trading only."
    elif not can_trade:
        notice = "This is a stored provider quote. Advance the demo market to start an explicitly simulated price path."

    if stock.current_price is None or stock.previous_close is None:
        raise MarketDataUnavailable(f"No current quote is available for '{stock.ticker}'.")
    return {
        "id": stock.id, "ticker": stock.ticker, "name": stock.name, "sector": stock.sector,
        "current_price": stock.current_price, "previous_close": stock.previous_close,
        "currency": stock.currency, "exchange": stock.exchange, "data_source": stock.data_source,
        "as_of": stock.quote_as_of, "notice": notice, "can_trade": can_trade,
    }


def list_stocks(db: Session, query: str = "") -> list[dict]:
    statement = select(Stock).where(Stock.current_price.is_not(None), Stock.previous_close.is_not(None))
    query = query.strip()
    if query:
        statement = statement.where(or_(
            Stock.ticker.icontains(query, autoescape=True),
            Stock.name.icontains(query, autoescape=True),
        ))
    stocks = db.scalars(statement.order_by(Stock.ticker)).all()
    return [get_quote(db, stock.ticker) for stock in stocks]


def get_history(db: Session, ticker: str) -> dict:
    stock = _stock(db, ticker)
    # Do not splice artificial prices into a real/provider history chart.
    sources = ("sample", "simulated") if stock.data_source in ("sample", "simulated") else ("live", "delayed", "historical")
    points = db.scalars(select(PriceSnapshot).where(
        PriceSnapshot.stock_id == stock.id,
        PriceSnapshot.data_source.in_(sources),
    ).order_by(PriceSnapshot.timestamp, PriceSnapshot.id)).all()
    return {"ticker": stock.ticker, "currency": stock.currency, "points": points}


def advance_sample_market(db: Session) -> dict:
    if settings.MARKET_MODE != "mock":
        raise MarketDataUnavailable("Demo price advancement requires MARKET_MODE=mock.")
    factors = (Decimal("0.98"), Decimal("1.02"), Decimal("1.03"), Decimal("0.97"))
    timestamp = utc_now()
    stocks = db.scalars(select(Stock).where(Stock.current_price.is_not(None))).all()
    for stock in stocks:
        factor = factors[stock.simulation_step % len(factors)]
        previous_price = stock.current_price
        stock.current_price = max(PRICE_UNIT, (previous_price * factor).quantize(PRICE_UNIT, rounding=ROUND_HALF_UP))
        if stock.previous_close is None:
            stock.previous_close = previous_price
        stock.simulation_step += 1
        stock.data_source = "simulated"
        stock.quote_as_of = timestamp
        stock.quote_fetched_at = timestamp
        db.add(PriceSnapshot(
            stock_id=stock.id, price=stock.current_price, previous_close=stock.previous_close,
            timestamp=timestamp, data_source="simulated",
        ))
    db.flush()
    return {"message": f"Advanced {len(stocks)} simulated quotes. Check limit orders to evaluate pending fills."}


def seed_sample_history(connection, stock_ids: dict[str, int]) -> None:
    catalogue = json.loads(SAMPLE_PRICES.read_text(), parse_float=Decimal)
    rows = catalogue["prices"]
    timestamps = [datetime.fromisoformat(row["timestamp"]) for row in rows]
    existing = set(connection.execute(select(
        PriceSnapshot.stock_id, PriceSnapshot.timestamp,
    ).where(
        PriceSnapshot.data_source == "sample",
        PriceSnapshot.timestamp >= min(timestamps),
        PriceSnapshot.timestamp <= max(timestamps),
    )).all())
    missing = []
    latest = {}
    for row, timestamp in zip(rows, timestamps):
        stock_id = stock_ids[row["ticker"]]
        latest[stock_id] = (timestamp, row["price"])
        if (stock_id, timestamp) not in existing:
            missing.append({
                "stock_id": stock_id, "price": row["price"], "previous_close": None,
                "timestamp": timestamp, "data_source": "sample",
            })
    if missing:
        connection.execute(PriceSnapshot.__table__.insert(), missing)
    for stock_id, (timestamp, price) in latest.items():
        connection.execute(Stock.__table__.update().where(
            Stock.id == stock_id, Stock.data_source == "sample",
            Stock.current_price == price, Stock.quote_as_of.is_(None),
        ).values(quote_as_of=timestamp))

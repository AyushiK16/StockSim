from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from app.config import settings
from app.errors import MarketDataUnavailable, SymbolNotFound


MOCK_PRICES: dict[str, Decimal] = {
    "AAPL": Decimal("200.00"),
    "MSFT": Decimal("400.00"),
    "GOOGL": Decimal("150.00"),
    "AMZN": Decimal("180.00"),
    "TSLA": Decimal("250.00"),
    "NVDA": Decimal("120.00"),
    "META": Decimal("500.00"),
    "NFLX": Decimal("600.00"),
}


def get_quote(db: Session, symbol: str) -> dict:
    symbol = symbol.strip().upper()
    if settings.MARKET_MODE == "live":
        raise MarketDataUnavailable(
            "Live market data is not implemented. Set MARKET_MODE=mock to use demo quotes."
        )
    if symbol not in MOCK_PRICES:
        raise SymbolNotFound(f"Stock symbol '{symbol}' was not found.")
    price = MOCK_PRICES[symbol]
    prev_close = price - Decimal("2.00")
    change = price - prev_close
    return {
        "symbol": symbol,
        "price": price,
        "change": change,
        "change_pct": change / prev_close * Decimal("100"),
        "prev_close": prev_close,
        "fetched_at": datetime.now(timezone.utc),
        "is_stale": False,
    }


def get_latest_price(db: Session, symbol: str) -> Decimal:
    return get_quote(db, symbol)["price"]

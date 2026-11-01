from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.config import settings
from app.models import PriceSnapshot
from app.services import market


@pytest.mark.parametrize(
    ("symbol", "price"),
    [("AAPL", 200), ("MSFT", 400), ("GOOGL", 150), ("AMZN", 180),
     ("TSLA", 250), ("NVDA", 120), ("META", 500), ("NFLX", 600)],
)
def test_fixed_mock_quotes(client, symbol, price):
    response = client.get(f"/api/stocks/{symbol}/quote")
    assert response.status_code == 200
    quote = response.json()
    assert quote["symbol"] == symbol
    assert quote["price"] == price
    assert quote["prev_close"] == price - 2
    assert quote["change"] == 2
    assert quote["change_pct"] == pytest.approx(2 / (price - 2) * 100)
    for field in ("price", "prev_close", "change", "change_pct"):
        assert isinstance(quote[field], (int, float))
    assert quote["is_stale"] is False
    assert datetime.fromisoformat(quote["fetched_at"]).utcoffset() == timedelta(0)


def test_quote_normalizes_symbol(client):
    response = client.get("/api/stocks/%20aapl%20/quote")
    assert response.status_code == 200
    assert response.json()["symbol"] == "AAPL"


def test_unknown_symbol_returns_structured_error(client):
    response = client.get("/api/stocks/unknown/quote")
    assert response.status_code == 404
    assert response.json()["code"] == "SYMBOL_NOT_FOUND"


def test_service_keeps_decimal_values(db_session):
    quote = market.get_quote(db_session, " aapl ")
    for field in ("price", "prev_close", "change", "change_pct"):
        assert isinstance(quote[field], Decimal)
    assert quote["symbol"] == "AAPL"
    assert quote["price"] == Decimal("200.00")
    assert quote["change_pct"] == Decimal("2.00") / Decimal("198.00") * Decimal("100")
    assert quote["fetched_at"].utcoffset() == timedelta(0)
    latest = market.get_latest_price(db_session, "aapl")
    assert isinstance(latest, Decimal)
    assert latest == Decimal("200.00")


def test_snapshot_round_trip_preserves_money_and_utc(db_session):
    timestamp = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone(timedelta(hours=2)))
    snapshot = PriceSnapshot(
        symbol="AAPL",
        price=Decimal("200.1234"),
        prev_close=Decimal("198.1234"),
        fetched_at=timestamp,
    )
    db_session.add(snapshot)
    db_session.commit()
    snapshot_id = snapshot.id
    db_session.expire_all()
    stored = db_session.get(PriceSnapshot, snapshot_id)
    assert isinstance(stored.price, Decimal)
    assert stored.price == Decimal("200.1234")
    assert stored.prev_close == Decimal("198.1234")
    assert stored.fetched_at == timestamp.astimezone(timezone.utc)
    assert stored.fetched_at.utcoffset() == timedelta(0)


def test_live_mode_is_explicitly_unavailable(client, monkeypatch):
    monkeypatch.setattr(settings, "MARKET_MODE", "live")
    response = client.get("/api/stocks/AAPL/quote")
    assert response.status_code == 503
    assert response.json()["code"] == "MARKET_DATA_UNAVAILABLE"

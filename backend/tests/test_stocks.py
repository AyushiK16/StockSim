from datetime import datetime, timedelta, timezone
from decimal import Decimal

import httpx
from sqlalchemy import select

from app.config import settings
from app.models import PriceSnapshot, Stock
from app.services import market


def test_quote_normalizes_ticker(client):
    response = client.get("/api/stocks/%20aapl%20/quote")
    assert response.status_code == 200
    assert response.json()["ticker"] == "AAPL"


def test_unknown_ticker_returns_structured_error(client):
    response = client.get("/api/stocks/unknown/quote")
    assert response.status_code == 404
    assert response.json()["code"] == "TICKER_NOT_FOUND"


def test_quote_does_not_invent_missing_prices(client, db_session):
    stock = db_session.scalar(select(Stock).where(Stock.ticker == "AAPL"))
    stock.current_price = None
    db_session.commit()
    response = client.get("/api/stocks/AAPL/quote")
    assert response.status_code == 503
    assert response.json()["code"] == "MARKET_DATA_UNAVAILABLE"


def test_snapshot_round_trip_preserves_money_and_utc(db_session):
    stock = db_session.scalar(select(Stock).where(Stock.ticker == "AAPL"))
    timestamp = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone(timedelta(hours=2)))
    snapshot = PriceSnapshot(
        stock_id=stock.id,
        price=Decimal("200.1234"),
        previous_close=Decimal("198.1234"),
        timestamp=timestamp,
        data_source="sample",
    )
    db_session.add(snapshot)
    db_session.commit()
    snapshot_id = snapshot.id
    db_session.expire_all()
    stored = db_session.get(PriceSnapshot, snapshot_id)
    assert stored.price == Decimal("200.1234")
    assert stored.previous_close == Decimal("198.1234")
    assert stored.timestamp == timestamp.astimezone(timezone.utc)
    assert stored.timestamp.utcoffset() == timedelta(0)


def test_missing_provider_key_disables_execution_without_hiding_stored_quotes(client, monkeypatch):
    monkeypatch.setattr(settings, "MARKET_MODE", "live")
    monkeypatch.setattr(settings, "FINNHUB_API_KEY", "")
    before = client.get("/api/portfolio").json()
    quote = client.get("/api/stocks/AAPL/quote")
    assert quote.status_code == 200
    assert quote.json()["can_trade"] is False
    order = client.post("/api/trade/orders", json={
        "ticker": "AAPL", "transaction_type": "BUY", "quantity": 1, "order_type": "MARKET",
    })
    assert order.status_code == 503
    after = client.get("/api/portfolio").json()
    assert after["cash_balance"] == before["cash_balance"]
    assert after["holdings"] == before["holdings"]


def test_stock_search_is_case_insensitive_and_treats_wildcards_literally(client):
    response = client.get("/api/stocks", params={"q": "  aPpLe "})
    assert response.status_code == 200
    assert [stock["ticker"] for stock in response.json()] == ["AAPL"]
    assert client.get("/api/stocks", params={"q": "%"}).json() == []


def test_invalid_provider_price_does_not_replace_valid_stored_price(client, db_session, monkeypatch):
    stock = db_session.scalar(select(Stock).where(Stock.ticker == "AAPL"))
    previous_price = stock.current_price
    monkeypatch.setattr(settings, "MARKET_MODE", "live")
    monkeypatch.setattr(settings, "FINNHUB_API_KEY", "test-only-key")
    monkeypatch.setattr(market.httpx, "get", lambda *args, **kwargs: httpx.Response(
        200, json={"c": 0.0000001, "pc": 198, "t": 1767351845},
        request=httpx.Request("GET", "https://example.invalid/quote"),
    ))
    response = client.get("/api/stocks/AAPL/quote")
    assert response.status_code == 200
    assert response.json()["can_trade"] is False
    db_session.expire_all()
    assert db_session.get(Stock, stock.id).current_price == previous_price


def test_expired_provider_quote_cannot_execute_when_provider_fails(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "MARKET_MODE", "live")
    monkeypatch.setattr(settings, "FINNHUB_API_KEY", "test-only-key")
    monkeypatch.setattr(market.httpx, "get", lambda *args, **kwargs: httpx.Response(
        200, json={"c": 197.4321, "pc": 194.1, "t": 1767351845},
        request=httpx.Request("GET", "https://example.invalid/quote"),
    ))
    quote = client.get("/api/stocks/AAPL/quote").json()
    assert quote["can_trade"] is True
    stock = db_session.scalar(select(Stock).where(Stock.ticker == "AAPL"))
    stock.quote_fetched_at = datetime(2000, 1, 1, tzinfo=timezone.utc)
    db_session.commit()

    def unavailable(*args, **kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(market.httpx, "get", unavailable)
    response = client.get("/api/stocks/AAPL/quote")
    assert response.json()["can_trade"] is False
    rejected = client.post("/api/trade/orders", json={
        "ticker": "AAPL", "transaction_type": "BUY", "quantity": 1, "order_type": "MARKET",
    })
    assert rejected.status_code == 503


def test_history_never_splices_artificial_prices_into_provider_series(client, db_session):
    stock = db_session.scalar(select(Stock).where(Stock.ticker == "AAPL"))
    stock.data_source = "delayed"
    db_session.add(PriceSnapshot(
        stock_id=stock.id, price=Decimal("201.1234"),
        timestamp=datetime(2026, 11, 28, 12, tzinfo=timezone.utc), data_source="delayed",
    ))
    db_session.commit()
    provider_history = client.get("/api/stocks/AAPL/history").json()
    assert [point["data_source"] for point in provider_history["points"]] == ["delayed"]
    stock.data_source = "sample"
    db_session.commit()
    artificial_history = client.get("/api/stocks/AAPL/history").json()
    assert {point["data_source"] for point in artificial_history["points"]} == {"sample"}

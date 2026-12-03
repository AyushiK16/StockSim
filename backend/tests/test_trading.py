from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.database_setup import initialize_database
from app.errors import InsufficientFunds, InsufficientShares
from app.models import Holding, Order, Portfolio, Stock, Transaction, User
from app.schemas.trading import OrderRequest
from app.services import market, trading


def set_price(db, price, ticker="AAPL"):
    stock = db.scalar(select(Stock).where(Stock.ticker == ticker))
    stock.current_price = Decimal(price)
    db.commit()


def submit(client, quantity=1, side="BUY", kind="MARKET", limit=None, ticker="AAPL"):
    payload = {"ticker": ticker, "quantity": quantity, "transaction_type": side, "order_type": kind}
    if limit is not None:
        payload["limit_price"] = limit
    return client.post("/api/trade/orders", json=payload)


def test_decimal_execution_weighted_cost_and_realized_profit(client, db_session):
    set_price(db_session, "10.1234")
    first = submit(client, 3).json()
    assert first["status"] == "FILLED"
    assert first["filled_price"] == 10.1234
    assert first["limit_price"] is None
    assert first["transaction_id"] is not None
    assert first["filled_at"].endswith("Z") or first["filled_at"].endswith("+00:00")
    set_price(db_session, "20.5678")
    assert submit(client, 2).status_code == 201
    holding = db_session.scalar(select(Holding))
    assert holding.quantity == 5
    assert holding.average_price == Decimal("14.3012")
    set_price(db_session, "25.4321")
    assert submit(client, 2, "SELL").status_code == 201
    result = client.get("/api/portfolio").json()
    assert result["cash_balance"] == 9979.3584
    assert result["invested_value"] == 42.9035
    assert result["current_value"] == 76.2963
    assert result["realized_profit_loss"] == 22.2619
    assert result["unrealized_profit_loss"] == 33.3928
    assert result["total_profit_loss"] == 55.6547
    trades = client.get("/api/portfolio/transactions").json()
    assert [trade["transaction_type"] for trade in trades] == ["SELL", "BUY", "BUY"]
    assert trades[0]["total_amount"] == 50.8642
    assert trades[0]["realized_profit_loss"] == 22.2619
    assert submit(client, 3, "SELL").status_code == 201
    assert db_session.scalar(select(Holding)) is None
    assert client.get("/api/portfolio").json()["invested_value"] == 0


@pytest.mark.parametrize("quantity", [0, -1, True, False, 1.5, "2", None, 10**100])
def test_quantity_is_strict_positive_integer(client, db_session, quantity):
    assert submit(client, quantity).status_code == 422
    assert db_session.scalar(select(func.count()).select_from(Transaction)) == 0
    assert db_session.scalar(select(Portfolio.cash_balance)) == Decimal("10000")


@pytest.mark.parametrize("price", [0, -1, True, "NaN", "Infinity", 1.12345])
def test_invalid_limit_prices_rejected(client, price):
    assert submit(client, kind="LIMIT", limit=price).status_code == 422


def test_market_must_not_accept_client_price_or_limit(client):
    payload = {"ticker": "AAPL", "transaction_type": "BUY", "quantity": 1, "order_type": "MARKET"}
    for extra in ({"limit_price": None}, {"limit_price": 1}, {"price": 1}):
        assert client.post("/api/trade/orders", json=payload | extra).status_code == 422
    assert submit(client, kind="LIMIT").status_code == 422


def test_cash_reservations_cancellation_and_immediate_limits(client, db_session):
    set_price(db_session, "100")
    pending = submit(client, 80, kind="LIMIT", limit=90).json()
    assert pending["status"] == "OPEN"
    result = client.get("/api/portfolio").json()
    assert result["cash_balance"] == 10000
    assert result["reserved_cash"] == 7200
    assert result["available_cash"] == 2800
    assert submit(client, 29).json()["code"] == "INSUFFICIENT_FUNDS"
    assert submit(client, 32, kind="LIMIT", limit=90).status_code == 400
    assert client.get("/api/portfolio/transactions").json() == []
    cancelled = client.post(f"/api/trade/orders/{pending['id']}/cancel")
    assert cancelled.json()["status"] == "CANCELLED"
    assert client.post(f"/api/trade/orders/{pending['id']}/cancel").status_code == 409
    assert client.get("/api/portfolio").json()["reserved_cash"] == 0
    immediate = submit(client, 2, kind="LIMIT", limit=110).json()
    assert immediate["status"] == "FILLED"
    assert immediate["filled_price"] == 100
    assert client.post(f"/api/trade/orders/{immediate['id']}/cancel").status_code == 409


def test_reserved_shares_and_pending_fill_excludes_own_reservation(client, db_session):
    set_price(db_session, "100")
    assert submit(client, 10).status_code == 201
    pending = submit(client, 8, "SELL", "LIMIT", 110).json()
    holding = client.get("/api/portfolio").json()["holdings"][0]
    assert holding["reserved_quantity"] == 8
    assert holding["available_quantity"] == 2
    assert submit(client, 3, "SELL").json()["code"] == "INSUFFICIENT_SHARES"
    assert submit(client, 3, "SELL", "LIMIT", 120).status_code == 400
    set_price(db_session, "115")
    processed = client.post("/api/trade/orders/process").json()
    assert processed["filled_order_ids"] == [pending["id"]]
    assert client.get("/api/portfolio").json()["holdings"][0]["quantity"] == 2
    assert client.get("/api/portfolio").json()["reserved_cash"] == 0
    assert client.post("/api/trade/orders/process").json()["filled_order_ids"] == []


def test_pending_buy_uses_favorable_price_and_preserves_other_reservations(client, db_session):
    set_price(db_session, "100")
    pending = submit(client, 80, kind="LIMIT", limit=90).json()
    other = submit(client, 20, kind="LIMIT", limit=80).json()
    set_price(db_session, "85")
    assert client.post("/api/trade/orders/process").json()["filled_order_ids"] == [pending["id"]]
    result = client.get("/api/portfolio").json()
    assert result["cash_balance"] == 3200
    assert result["reserved_cash"] == 1600
    assert result["available_cash"] == 1600
    assert client.get("/api/trade/orders").json()[0]["id"] == other["id"]


def test_live_fallback_quote_never_executes_orders(client, db_session, monkeypatch):
    set_price(db_session, "100")
    assert submit(client, 2).status_code == 201
    another = submit(client, 1, kind="LIMIT", limit=85).json()
    pending = submit(client, 3, kind="LIMIT", limit=90).json()
    real_quote = market.get_quote
    calls = []

    def unavailable(db, ticker):
        calls.append(ticker)
        quote = real_quote(db, ticker)
        quote.update(can_trade=False, notice="Provider unavailable; last known quote only.")
        return quote

    set_price(db_session, "80")
    monkeypatch.setattr(market, "get_quote", unavailable)
    assert submit(client).status_code == 503
    assert submit(client, kind="LIMIT", limit=70).status_code == 503
    calls.clear()
    processed = client.post("/api/trade/orders/process").json()
    assert calls == ["AAPL"]
    assert processed["filled_order_ids"] == []
    assert "Provider unavailable" in processed["notices"][0]
    orders = client.get("/api/trade/orders").json()
    assert {order["id"] for order in orders if order["status"] == "OPEN"} == {pending["id"], another["id"]}
    assert db_session.scalar(select(func.count()).select_from(Transaction)) == 1


def test_process_skips_unavailable_ticker_and_fills_other_orders(client, db_session):
    set_price(db_session, "100", "AAPL")
    set_price(db_session, "100", "MSFT")
    missing = submit(client, kind="LIMIT", limit=90).json()
    fillable = submit(client, kind="LIMIT", limit=90, ticker="MSFT").json()
    apple = db_session.scalar(select(Stock).where(Stock.ticker == "AAPL"))
    apple.current_price = None
    db_session.commit()
    set_price(db_session, "80", "MSFT")
    result = client.post("/api/trade/orders/process").json()
    assert result["filled_order_ids"] == [fillable["id"]]
    assert result["notices"]
    orders = {order["id"]: order for order in client.get("/api/trade/orders").json()}
    assert orders[missing["id"]]["status"] == "OPEN"


def test_snapshot_failure_rolls_back_entire_fill(client, db_session, monkeypatch):
    set_price(db_session, "100")
    before = client.get("/api/portfolio/history").json()

    def fail_snapshot(*args):
        raise RuntimeError("snapshot persistence failed")

    monkeypatch.setattr(trading, "record_snapshot", fail_snapshot)
    with pytest.raises(RuntimeError, match="snapshot persistence failed"):
        submit(client, 2)
    assert db_session.scalar(select(Portfolio.cash_balance)) == Decimal("10000")
    assert db_session.scalar(select(func.count()).select_from(Holding)) == 0
    assert db_session.scalar(select(func.count()).select_from(Transaction)) == 0
    assert db_session.scalar(select(func.count()).select_from(Order)) == 0
    assert client.get("/api/portfolio/history").json() == before


def test_order_ownership_and_processing_isolation(client, db_session):
    set_price(db_session, "100")
    db_session.add(User(id=2, email="other@stocksim.local"))
    db_session.flush()
    other = Portfolio(user_id=2, cash_balance=Decimal("1000"))
    db_session.add(other)
    db_session.flush()
    stock_id = db_session.scalar(select(Stock.id).where(Stock.ticker == "AAPL"))
    foreign_order = Order(portfolio_id=other.id, stock_id=stock_id, transaction_type="BUY",
                          order_type="LIMIT", quantity=1, limit_price=Decimal("110"), status="OPEN")
    db_session.add(foreign_order)
    db_session.commit()
    foreign_id = foreign_order.id
    assert client.get("/api/trade/orders").json() == []
    assert client.post(f"/api/trade/orders/{foreign_id}/cancel").status_code == 404
    assert client.post("/api/trade/orders/process").json()["filled_order_ids"] == []
    assert db_session.get(Order, foreign_id).status == "OPEN"
    assert db_session.get(Portfolio, other.id).cash_balance == Decimal("1000")


@pytest.mark.parametrize("side", ["BUY", "SELL"])
def test_concurrent_orders_cannot_overspend_or_oversell(tmp_path, side, monkeypatch):
    monkeypatch.setattr(settings, "MARKET_MODE", "mock")
    engine = create_engine(f"sqlite:///{tmp_path / 'concurrent.db'}", connect_args={"check_same_thread": False})
    initialize_database(engine)
    with Session(engine) as db:
        portfolio = db.scalar(select(Portfolio))
        portfolio.cash_balance = Decimal("100")
        stock = db.scalar(select(Stock).where(Stock.ticker == "AAPL"))
        stock.current_price = Decimal("100")
        if side == "SELL":
            db.add(Holding(portfolio_id=portfolio.id, stock_id=stock.id, quantity=1, average_price=Decimal("75")))
        db.commit()
    barrier = Barrier(2)

    def place():
        with Session(engine) as db:
            user = db.get(User, 1)  # Both sessions read before either acquires the write lock.
            barrier.wait(timeout=10)
            try:
                trading.create_order(db, user, OrderRequest(
                    ticker="AAPL", transaction_type=side, quantity=1, order_type="MARKET",
                ))
                return "filled"
            except (InsufficientFunds, InsufficientShares):
                return "rejected"

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            assert sorted(pool.map(lambda _: place(), range(2))) == ["filled", "rejected"]
        with Session(engine) as db:
            assert db.scalar(select(func.count()).select_from(Transaction)) == 1
            assert db.scalar(select(func.count()).select_from(Order)) == 1
            assert db.scalar(select(Portfolio.cash_balance)) == Decimal("0" if side == "BUY" else "200")
            holding = db.scalar(select(Holding))
            assert (holding.quantity if holding else 0) == (1 if side == "BUY" else 0)
    finally:
        engine.dispose()


def test_cancelling_sell_releases_shares_without_changing_ownership(client, db_session):
    set_price(db_session, "100")
    assert submit(client, 5).status_code == 201
    pending = submit(client, 5, "SELL", "LIMIT", 110).json()
    before = client.get("/api/portfolio").json()
    assert before["holdings"][0]["available_quantity"] == 0
    assert client.post(f"/api/trade/orders/{pending['id']}/cancel").status_code == 200
    after = client.get("/api/portfolio").json()
    assert after["cash_balance"] == before["cash_balance"]
    assert after["holdings"][0]["quantity"] == 5
    assert after["holdings"][0]["available_quantity"] == 5
    assert after["holdings"][0]["reserved_quantity"] == 0
    assert len(client.get("/api/portfolio/transactions").json()) == 1


def test_failed_pending_fill_preserves_reservation_and_all_account_state(client, db_session, monkeypatch):
    set_price(db_session, "100")
    pending = submit(client, 10, kind="LIMIT", limit=90).json()
    set_price(db_session, "80")
    before = client.get("/api/portfolio/history").json()

    def fail_snapshot(*args):
        raise RuntimeError("pending snapshot failed")

    monkeypatch.setattr(trading, "record_snapshot", fail_snapshot)
    with pytest.raises(RuntimeError, match="pending snapshot failed"):
        client.post("/api/trade/orders/process")
    order = client.get("/api/trade/orders").json()[0]
    assert order["id"] == pending["id"]
    assert order["status"] == "OPEN"
    assert order["transaction_id"] is None
    portfolio = client.get("/api/portfolio").json()
    assert portfolio["cash_balance"] == 10000
    assert portfolio["reserved_cash"] == 900
    assert portfolio["holdings"] == []
    assert client.get("/api/portfolio/transactions").json() == []
    assert client.get("/api/portfolio/history").json() == before


def test_rounded_average_never_changes_actual_cost_or_total_profit(client, db_session):
    before = client.get("/api/portfolio").json()["total_value"]
    set_price(db_session, "200")
    assert submit(client, 1).status_code == 201
    set_price(db_session, "196")
    assert submit(client, 2).status_code == 201
    portfolio = client.get("/api/portfolio").json()
    assert portfolio["holdings"][0]["average_price"] == 197.3333
    assert portfolio["invested_value"] == 592
    assert portfolio["total_profit_loss"] == -4
    assert portfolio["total_value"] == before - 4

    assert submit(client, 1, "SELL").status_code == 201
    partial = client.get("/api/portfolio").json()
    assert partial["realized_profit_loss"] == -1.3333
    assert partial["unrealized_profit_loss"] == -2.6667
    assert partial["total_profit_loss"] == -4
    assert partial["holdings"][0]["average_price"] == 197.3333
    assert submit(client, 2, "SELL").status_code == 201
    closed = client.get("/api/portfolio").json()
    assert closed["holdings"] == []
    assert closed["cash_balance"] == before - 4
    assert closed["total_profit_loss"] == -4


def test_order_cannot_spend_wallet_cash_in_another_currency(client, db_session):
    db_session.add(Stock(
        ticker="INRTEST", name="Rupee sample", sector="Sample", currency="INR",
        exchange="NSE", current_price=Decimal("200"), previous_close=Decimal("198"),
        data_source="sample",
    ))
    db_session.commit()
    before = client.get("/api/portfolio").json()
    rejected = submit(client, ticker="INRTEST")
    assert rejected.status_code == 400
    assert rejected.json()["code"] == "CURRENCY_MISMATCH"
    after = client.get("/api/portfolio").json()
    assert after["cash_balance"] == before["cash_balance"]
    assert after["holdings"] == before["holdings"]


def test_pending_order_does_not_fill_after_currency_metadata_changes(client, db_session):
    set_price(db_session, "100")
    pending = submit(client, kind="LIMIT", limit=90).json()
    stock = db_session.scalar(select(Stock).where(Stock.ticker == "AAPL"))
    stock.currency = "INR"
    stock.current_price = Decimal("80")
    db_session.commit()
    processed = client.post("/api/trade/orders/process").json()
    assert processed["filled_order_ids"] == []
    assert processed["notices"]
    assert client.get("/api/trade/orders").json()[0]["status"] == "OPEN"
    assert client.get("/api/portfolio").json()["reserved_cash"] == 90
    assert client.post(f"/api/trade/orders/{pending['id']}/cancel").status_code == 200

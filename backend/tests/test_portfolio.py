from decimal import Decimal

from sqlalchemy import select

from app.models import Holding, Portfolio, PortfolioSnapshot, Stock, Transaction, User, Watchlist


def test_portfolio_values_only_current_users_holdings(client, db_session):
    current_portfolio = db_session.scalar(select(Portfolio).where(Portfolio.user_id == 1))
    apple = db_session.scalar(select(Stock).where(Stock.ticker == "AAPL"))
    microsoft = db_session.scalar(select(Stock).where(Stock.ticker == "MSFT"))
    apple.current_price = Decimal("200.1234")
    db_session.add(User(id=2, email="other@stocksim.local"))
    db_session.flush()
    other_portfolio = Portfolio(user_id=2, cash_balance=Decimal("500"))
    db_session.add(other_portfolio)
    db_session.flush()
    db_session.add_all([
        Holding(portfolio_id=current_portfolio.id, stock_id=apple.id, quantity=2,
                average_price=Decimal("190.1250")),
        Holding(portfolio_id=other_portfolio.id, stock_id=microsoft.id, quantity=9,
                average_price=Decimal("350")),
    ])
    db_session.commit()

    response = client.get("/api/portfolio")
    assert response.status_code == 200
    holdings = response.json()["holdings"]
    assert [holding["ticker"] for holding in holdings] == ["AAPL"]
    assert holdings[0]["invested_value"] == 380.25
    assert holdings[0]["current_value"] == 400.2468
    assert holdings[0]["profit_loss"] == 19.9968


def test_portfolio_does_not_use_cost_as_missing_market_price(client, db_session):
    portfolio = db_session.scalar(select(Portfolio).where(Portfolio.user_id == 1))
    stock = db_session.scalar(select(Stock).where(Stock.ticker == "AAPL"))
    stock.current_price = None
    db_session.add(Holding(
        portfolio_id=portfolio.id, stock_id=stock.id,
        quantity=2, average_price=Decimal("190.1250"),
    ))
    db_session.commit()

    response = client.get("/api/portfolio")
    assert response.status_code == 503
    assert response.json()["code"] == "MARKET_DATA_UNAVAILABLE"


def test_history_records_actual_observations_and_gets_do_not_mutate(client, db_session):
    stock = db_session.scalar(select(Stock).where(Stock.ticker == "AAPL"))
    stock.current_price = Decimal("100")
    db_session.commit()
    initial = client.get("/api/portfolio/history").json()["points"]
    assert len(initial) == 1
    assert initial[0]["cash_balance"] == initial[0]["total_value"] == 10000
    assert initial[0]["holdings_value"] == 0
    assert initial[0]["data_sources"] == ["simulated"]
    order = client.post("/api/trade/orders", json={
        "ticker": "AAPL", "transaction_type": "BUY", "order_type": "MARKET", "quantity": 2,
    })
    assert order.status_code == 201
    observed = client.get("/api/portfolio/history").json()["points"]
    assert len(observed) == 2
    assert observed[-1]["cash_balance"] == 9800
    assert observed[-1]["holdings_value"] == 200
    assert observed[-1]["total_value"] == 10000
    assert observed[-1]["data_sources"] == ["sample"]
    stock.current_price = Decimal("110")
    stock.data_source = "simulated"
    db_session.commit()
    assert client.get("/api/portfolio").json()["total_value"] == 10020
    assert client.get("/api/portfolio/history").json()["points"] == observed
    assert client.post("/api/trade/orders/process").status_code == 200
    refreshed = client.get("/api/portfolio/history").json()["points"]
    assert len(refreshed) == 3
    assert refreshed[-1]["holdings_value"] == 220
    assert refreshed[-1]["total_value"] == 10020
    assert refreshed[-1]["data_sources"] == ["simulated"]
    assert [point["timestamp"] for point in refreshed] == sorted(point["timestamp"] for point in refreshed)


def test_watchlist_is_idempotent_normalized_and_user_isolated(client, db_session):
    db_session.add(User(id=2, email="other@stocksim.local"))
    db_session.flush()
    microsoft = db_session.scalar(select(Stock).where(Stock.ticker == "MSFT"))
    db_session.add(Watchlist(user_id=2, stock_id=microsoft.id))
    db_session.commit()
    for _ in range(2):
        added = client.post("/api/portfolio/watchlist", json={"ticker": "  aapl "})
        assert added.status_code == 200
        assert added.json()["ticker"] == "AAPL"
        assert added.json()["data_source"] == "sample"
        assert added.json()["can_trade"] is True
    assert [stock["ticker"] for stock in client.get("/api/portfolio/watchlist").json()] == ["AAPL"]
    for _ in range(2):
        assert client.delete("/api/portfolio/watchlist/AAPL").status_code == 204
    assert client.delete("/api/portfolio/watchlist/DOESNOTEXIST").status_code == 204
    assert client.get("/api/portfolio/watchlist").json() == []
    assert db_session.scalars(select(Watchlist).where(Watchlist.user_id == 2)).one().stock_id == microsoft.id
    assert client.post("/api/portfolio/watchlist", json={"ticker": "UNKNOWN"}).status_code == 404


def test_transactions_and_history_are_user_isolated(client, db_session):
    db_session.add(User(id=2, email="other@stocksim.local"))
    db_session.flush()
    other = Portfolio(user_id=2, cash_balance=Decimal("500"))
    db_session.add(other)
    db_session.flush()
    stock = db_session.scalar(select(Stock).where(Stock.ticker == "AAPL"))
    db_session.add(Transaction(
        portfolio_id=other.id, stock_id=stock.id, transaction_type="SELL", quantity=1,
        price=Decimal("20"), total_amount=Decimal("20"), realized_profit_loss=Decimal("10"),
    ))
    db_session.add(PortfolioSnapshot(
        portfolio_id=other.id, cash_balance=Decimal("500"), holdings_value=Decimal("0"),
        total_value=Decimal("500"), data_sources=["simulated"],
    ))
    db_session.commit()
    assert client.get("/api/portfolio/transactions").json() == []
    assert client.get("/api/portfolio").json()["realized_profit_loss"] == 0
    assert all(point["total_value"] == 10000 for point in client.get("/api/portfolio/history").json()["points"])


def test_missing_held_price_blocks_fills_without_fake_observations(client, db_session):
    portfolio = db_session.scalar(select(Portfolio))
    stock = db_session.scalar(select(Stock).where(Stock.ticker == "AAPL"))
    stock.current_price = None
    db_session.add(Holding(
        portfolio_id=portfolio.id, stock_id=stock.id, quantity=1, average_price=Decimal("100"),
    ))
    db_session.commit()
    before = client.get("/api/portfolio/history").json()
    result = client.post("/api/trade/orders/process")
    assert result.status_code == 200
    assert result.json()["filled_order_ids"] == []
    assert any("Account observation unavailable" in notice for notice in result.json()["notices"])
    assert client.get("/api/portfolio/history").json() == before
    assert client.post("/api/trade/orders", json={
        "ticker": "MSFT", "transaction_type": "BUY", "order_type": "MARKET", "quantity": 1,
    }).status_code == 503
    assert db_session.scalar(select(Portfolio.cash_balance)) == Decimal("10000")
    assert db_session.scalar(select(Transaction)) is None

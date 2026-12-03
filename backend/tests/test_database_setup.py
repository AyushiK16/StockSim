from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database_setup import initialize_database
from app.models import Holding, Order, Portfolio, PortfolioSnapshot, PriceSnapshot, Stock, Transaction, Watchlist


@pytest.fixture
def legacy_engine(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE users (id INTEGER PRIMARY KEY, email VARCHAR(255) NOT NULL UNIQUE, created_at DATETIME NOT NULL)")
        connection.exec_driver_sql("CREATE TABLE portfolios (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL UNIQUE REFERENCES users(id), cash_balance NUMERIC(14,4) NOT NULL)")
        connection.exec_driver_sql("CREATE TABLE holdings (id INTEGER PRIMARY KEY, portfolio_id INTEGER NOT NULL REFERENCES portfolios(id), symbol VARCHAR(10) NOT NULL, quantity INTEGER NOT NULL, avg_cost NUMERIC(14,4) NOT NULL, UNIQUE(portfolio_id, symbol))")
        connection.exec_driver_sql("CREATE TABLE transactions (id INTEGER PRIMARY KEY, portfolio_id INTEGER NOT NULL REFERENCES portfolios(id), symbol VARCHAR(10) NOT NULL, type VARCHAR(4) NOT NULL, quantity INTEGER NOT NULL, price NUMERIC(14,4) NOT NULL, total NUMERIC(14,4) NOT NULL, realized_pl NUMERIC(14,4), created_at DATETIME NOT NULL)")
        connection.exec_driver_sql("CREATE TABLE price_snapshots (id INTEGER PRIMARY KEY, symbol VARCHAR(10) NOT NULL, price NUMERIC(14,4) NOT NULL, prev_close NUMERIC(14,4), fetched_at DATETIME NOT NULL)")
        connection.exec_driver_sql("INSERT INTO users VALUES (1, 'demo@stocksim.local', '2026-01-02 03:04:05')")
        connection.exec_driver_sql("INSERT INTO portfolios VALUES (7, 1, 1234.5678)")
        connection.exec_driver_sql("INSERT INTO holdings VALUES (11, 7, 'AAPL', 2, 190.1250)")
        connection.exec_driver_sql("INSERT INTO transactions VALUES (21, 7, 'AAPL', 'SELL', 1, 193.6250, 193.6250, 3.5000, '2026-01-02 03:04:05')")
        connection.exec_driver_sql("INSERT INTO price_snapshots VALUES (31, 'AAPL', 200.1234, 198.1234, '2026-01-02 03:04:05')")
    yield engine
    engine.dispose()


def test_legacy_upgrade_preserves_financial_records(legacy_engine):
    initialize_database(legacy_engine)
    initialize_database(legacy_engine)
    with Session(legacy_engine) as db:
        stock = db.scalar(select(Stock).where(Stock.ticker == "AAPL"))
        portfolio = db.get(Portfolio, 7)
        holding = db.get(Holding, 11)
        transaction = db.get(Transaction, 21)
        snapshot = db.get(PriceSnapshot, 31)
        assert portfolio.cash_balance == Decimal("1234.5678")
        assert holding.portfolio_id == transaction.portfolio_id == portfolio.id
        assert holding.stock_id == transaction.stock_id == snapshot.stock_id == stock.id
        assert holding.quantity == 2
        assert holding.average_price == Decimal("190.1250")
        assert transaction.transaction_type == "SELL"
        assert transaction.price == transaction.total_amount == Decimal("193.6250")
        assert transaction.realized_profit_loss == Decimal("3.5000")
        assert snapshot.price == Decimal("200.1234")
        assert snapshot.previous_close == Decimal("198.1234")
        assert transaction.timestamp == snapshot.timestamp == datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)


def test_invalid_legacy_data_rolls_back_entire_upgrade(legacy_engine):
    with legacy_engine.begin() as connection:
        connection.exec_driver_sql("UPDATE transactions SET quantity = 0 WHERE id = 21")
    with pytest.raises(IntegrityError):
        initialize_database(legacy_engine)
    with legacy_engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT cash_balance FROM portfolios WHERE id = 7").scalar_one() == 1234.5678
        assert connection.exec_driver_sql("SELECT symbol, quantity, avg_cost FROM holdings WHERE id = 11").one() == ("AAPL", 2, 190.125)
        assert connection.exec_driver_sql("SELECT symbol, quantity FROM transactions WHERE id = 21").one() == ("AAPL", 0)
        assert "stocks" not in inspect(connection).get_table_names()


def test_unknown_legacy_ticker_is_preserved_without_invented_price(legacy_engine):
    with legacy_engine.begin() as connection:
        connection.exec_driver_sql("UPDATE holdings SET symbol = 'unknown' WHERE id = 11")
    initialize_database(legacy_engine)
    with Session(legacy_engine) as db:
        stock = db.scalar(select(Stock).where(Stock.ticker == "UNKNOWN"))
        assert db.get(Holding, 11).stock_id == stock.id
        assert stock.current_price is None
        assert stock.previous_close is None
        assert db.get(Holding, 11).average_price == Decimal("190.1250")


def test_watchlist_enforces_unique_entries_and_stock_references(db_session):
    stock = db_session.scalar(select(Stock).where(Stock.ticker == "AAPL"))
    stock_id = stock.id
    db_session.add(Watchlist(user_id=1, stock_id=stock_id))
    db_session.commit()
    db_session.add(Watchlist(user_id=1, stock_id=stock_id))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
    db_session.add(Watchlist(user_id=1, stock_id=999999))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_existing_stock_quote_columns_added_without_repricing(legacy_engine):
    with legacy_engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE stocks (id INTEGER PRIMARY KEY, ticker VARCHAR(20) NOT NULL UNIQUE, "
            "name VARCHAR(255) NOT NULL, sector VARCHAR(100) NOT NULL, current_price NUMERIC(14,4), "
            "previous_close NUMERIC(14,4), currency VARCHAR(3) NOT NULL, exchange VARCHAR(30) NOT NULL, "
            "data_source VARCHAR(20) NOT NULL)"
        )
        connection.exec_driver_sql(
            "INSERT INTO stocks VALUES (42, 'AAPL', 'Existing Apple', 'Technology', "
            "250.1234, 240.5678, 'USD', 'NASDAQ', 'delayed')"
        )
    initialize_database(legacy_engine)
    with Session(legacy_engine) as db:
        stock = db.get(Stock, 42)
        assert stock.current_price == Decimal("250.1234")
        assert stock.previous_close == Decimal("240.5678")
        assert stock.data_source == "delayed"
        assert stock.quote_as_of is None
        assert stock.quote_fetched_at is None
        assert stock.simulation_step == 0
        assert db.get(Holding, 11).stock_id == 42
        snapshot = db.scalars(select(PortfolioSnapshot).where(PortfolioSnapshot.portfolio_id == 7)).one()
        assert snapshot.cash_balance == Decimal("1234.5678")
        assert snapshot.holdings_value == Decimal("500.2468")
        assert snapshot.total_value == Decimal("1734.8146")
        assert snapshot.data_sources == ["delayed"]


def test_initial_account_observation_is_actual_and_idempotent(legacy_engine):
    initialize_database(legacy_engine)
    with Session(legacy_engine) as db:
        point = db.scalars(select(PortfolioSnapshot).where(PortfolioSnapshot.portfolio_id == 7)).one()
        original_timestamp = point.timestamp
        stock = db.scalar(select(Stock).where(Stock.ticker == "AAPL"))
        assert point.holdings_value == stock.current_price * 2
        assert point.total_value == point.cash_balance + point.holdings_value
        assert point.timestamp > datetime(2026, 1, 2, tzinfo=timezone.utc)
    initialize_database(legacy_engine)
    with Session(legacy_engine) as db:
        points = db.scalars(select(PortfolioSnapshot).where(PortfolioSnapshot.portfolio_id == 7)).all()
        assert len(points) == 1
        assert points[0].timestamp == original_timestamp


def test_missing_legacy_quote_does_not_invent_account_history(legacy_engine):
    with legacy_engine.begin() as connection:
        connection.exec_driver_sql("UPDATE holdings SET symbol = 'UNKNOWN' WHERE id = 11")
    initialize_database(legacy_engine)
    with Session(legacy_engine) as db:
        assert db.scalar(select(PortfolioSnapshot).where(PortfolioSnapshot.portfolio_id == 7)) is None


@pytest.mark.parametrize("values", [
    {"quantity": 0, "limit_price": Decimal("1")},
    {"quantity": 1, "limit_price": None},
    {"quantity": 1, "limit_price": Decimal("-1")},
    {"quantity": 1, "limit_price": Decimal("1"), "status": "FILLED"},
])
def test_order_integrity_rejects_invalid_financial_state(db_session, values):
    portfolio = db_session.scalar(select(Portfolio))
    stock = db_session.scalar(select(Stock).where(Stock.ticker == "AAPL"))
    db_session.add(Order(
        portfolio_id=portfolio.id, stock_id=stock.id,
        transaction_type="BUY", order_type="LIMIT", **values,
    ))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

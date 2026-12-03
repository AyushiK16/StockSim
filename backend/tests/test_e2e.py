from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import main
from app.models import Portfolio, Stock, User


def test_startup_preserves_existing_balance_and_stock_prices(test_engine):
    with Session(test_engine) as db:
        portfolio = db.scalar(select(Portfolio).where(Portfolio.user_id == 1))
        portfolio.cash_balance = Decimal("1234.5678")
        stock = db.scalar(select(Stock).where(Stock.ticker == "AAPL"))
        stock.current_price = Decimal("210.1234")
        stock_id = stock.id
        db.commit()

    for _ in range(2):
        with TestClient(main.app) as client:
            response = client.get("/api/portfolio")
            assert response.status_code == 200
            assert response.json()["cash_balance"] == 1234.5678
            quote = client.get("/api/stocks/AAPL/quote")
            assert quote.json()["current_price"] == 210.1234
            assert quote.json()["id"] == stock_id

    with Session(test_engine) as db:
        assert db.scalar(select(func.count()).select_from(User)) == 1
        assert db.scalar(select(func.count()).select_from(Portfolio)) == 1
        assert db.scalar(select(func.count()).select_from(Stock).where(Stock.ticker == "AAPL")) == 1

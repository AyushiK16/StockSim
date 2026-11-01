from datetime import timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import main
from app.models import Portfolio, User


def test_health_quote_and_portfolio_flow(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
    quote = client.get("/api/stocks/AAPL/quote")
    assert quote.status_code == 200
    assert quote.json()["price"] == 200
    portfolio = client.get("/api/portfolio")
    assert portfolio.status_code == 200
    assert portfolio.json() == {"cash_balance": 10000, "holdings": []}


def test_startup_seeds_once_and_preserves_balance(test_engine):
    with TestClient(main.app) as client:
        response = client.get("/api/portfolio")
        assert response.status_code == 200
        assert response.json() == {"cash_balance": 10000, "holdings": []}

    with Session(test_engine) as db:
        user = db.get(User, 1)
        assert user.email == "demo@stocksim.local"
        assert user.created_at.utcoffset() == timedelta(0)
        portfolio = db.scalar(select(Portfolio).where(Portfolio.user_id == 1))
        portfolio.cash_balance = Decimal("1234.5678")
        db.commit()

    with TestClient(main.app) as client:
        response = client.get("/api/portfolio")
        assert response.status_code == 200
        assert response.json()["cash_balance"] == 1234.5678

    with Session(test_engine) as db:
        assert db.scalar(select(func.count()).select_from(User)) == 1
        assert db.scalar(select(func.count()).select_from(Portfolio)) == 1

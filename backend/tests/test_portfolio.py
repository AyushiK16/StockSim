from decimal import Decimal

from sqlalchemy import select

from app.models import Holding, Portfolio, User
from app.services import portfolio


def test_seeded_portfolio(client, db_session):
    response = client.get("/api/portfolio")
    assert response.status_code == 200
    assert response.json() == {"cash_balance": 10000, "holdings": []}
    assert isinstance(response.json()["cash_balance"], (int, float))
    user = db_session.get(User, 1)
    assert user.email == "demo@stocksim.local"
    result = portfolio.get_portfolio(db_session, user)
    assert isinstance(result["cash_balance"], Decimal)


def test_portfolio_returns_current_users_holdings(client, db_session):
    current_portfolio = db_session.scalar(select(Portfolio).where(Portfolio.user_id == 1))
    db_session.add(User(id=2, email="other@stocksim.local"))
    db_session.flush()
    other_portfolio = Portfolio(user_id=2, cash_balance=Decimal("500"))
    db_session.add(other_portfolio)
    db_session.flush()
    db_session.add_all([
        Holding(portfolio_id=current_portfolio.id, symbol="AAPL", quantity=2,
                avg_cost=Decimal("190.1250")),
        Holding(portfolio_id=other_portfolio.id, symbol="MSFT", quantity=9,
                avg_cost=Decimal("350")),
    ])
    db_session.commit()

    response = client.get("/api/portfolio")
    assert response.status_code == 200
    assert response.json() == {
        "cash_balance": 10000,
        "holdings": [{"symbol": "AAPL", "quantity": 2, "avg_cost": 190.125}],
    }
    assert isinstance(response.json()["holdings"][0]["avg_cost"], (int, float))

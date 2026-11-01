from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Holding, Portfolio, User


def get_portfolio(db: Session, user: User) -> dict:
    portfolio = db.execute(
        select(Portfolio).where(Portfolio.user_id == user.id)
    ).scalar_one()
    holdings = db.scalars(
        select(Holding)
        .where(Holding.portfolio_id == portfolio.id)
        .order_by(Holding.symbol)
    ).all()
    return {"cash_balance": portfolio.cash_balance, "holdings": holdings}

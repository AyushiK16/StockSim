from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.deps import get_current_user, get_db
from app.models import User
from app.schemas.stocks import PriceHistoryResponse, StockResponse
from app.services import market


router = APIRouter(prefix="/stocks", tags=["stocks"])


@router.get("", response_model=list[StockResponse])
def stocks(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    q: str = "",
) -> list[dict]:
    result = market.list_stocks(db, q)
    db.commit()
    return result


@router.post("/advance")
def advance(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    db.rollback()
    db.execute(text("BEGIN IMMEDIATE"))
    try:
        result = market.advance_sample_market(db)
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise


@router.get("/{ticker}/quote", response_model=StockResponse)
def quote(
    ticker: str,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    result = market.get_quote(db, ticker)
    db.commit()
    return result


@router.get("/{ticker}/history", response_model=PriceHistoryResponse)
def history(
    ticker: str,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    return market.get_history(db, ticker)

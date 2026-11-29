from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.deps import get_current_user, get_db
from app.models import User
from app.schemas.portfolio import PortfolioHistoryResponse, PortfolioResponse, TransactionResponse, WatchlistRequest
from app.schemas.stocks import StockResponse
from app.services import portfolio


router = APIRouter(prefix="/portfolio", tags=["portfolio"])
Database = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.get("", response_model=PortfolioResponse)
def get_portfolio(db: Database, current_user: CurrentUser) -> dict:
    return portfolio.get_portfolio(db, current_user)


@router.get("/transactions", response_model=list[TransactionResponse])
def get_transactions(db: Database, current_user: CurrentUser) -> list[dict]:
    return portfolio.get_transactions(db, current_user)


@router.get("/history", response_model=PortfolioHistoryResponse)
def get_history(db: Database, current_user: CurrentUser) -> dict:
    return portfolio.get_history(db, current_user)


@router.get("/watchlist", response_model=list[StockResponse])
def get_watchlist(db: Database, current_user: CurrentUser) -> list[dict]:
    return portfolio.get_watchlist(db, current_user)


@router.post("/watchlist", response_model=StockResponse)
def add_watchlist(request: WatchlistRequest, db: Database, current_user: CurrentUser) -> dict:
    return portfolio.add_watchlist(db, current_user, request.ticker)


@router.delete("/watchlist/{ticker}", status_code=status.HTTP_204_NO_CONTENT)
def delete_watchlist(ticker: str, db: Database, current_user: CurrentUser) -> Response:
    portfolio.delete_watchlist(db, current_user, ticker)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

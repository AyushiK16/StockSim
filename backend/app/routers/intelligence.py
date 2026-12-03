from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.deps import get_current_user, get_db
from app.models import User
from app.schemas.intelligence import (
    NewsArticle,
    Sentiment,
    SentimentHistory,
    SentimentSummary,
)
from app.services import intelligence


router = APIRouter(tags=["intelligence"])


@router.get("/news", response_model=list[NewsArticle])
def news_feed(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    ticker: str | None = None,
    category: str | None = None,
    sentiment: Sentiment | None = None,
    search: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[dict]:
    return intelligence.list_news(
        ticker=ticker,
        category=category,
        sentiment=sentiment,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get("/news/{ticker}", response_model=list[NewsArticle])
def news_for_ticker(
    ticker: str,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[dict]:
    return intelligence.list_news(ticker=ticker, limit=limit, offset=offset)


@router.get("/sentiment/{ticker}", response_model=SentimentSummary)
def sentiment_summary(
    ticker: str,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    return intelligence.get_sentiment_summary(ticker)


@router.get("/sentiment/{ticker}/history", response_model=SentimentHistory)
def sentiment_history(
    ticker: str,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    return intelligence.get_sentiment_history(ticker)
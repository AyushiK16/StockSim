from datetime import date as date_type
from datetime import datetime
from typing import Literal

from pydantic import BaseModel


Sentiment = Literal["positive", "negative", "neutral"]


class NewsArticle(BaseModel):
    id: int
    ticker: str
    headline: str
    summary: str
    source: str
    published_at: datetime
    category: str
    sentiment: Sentiment
    sentiment_score: float
    is_sample: bool


class SentimentSummary(BaseModel):
    ticker: str
    article_count: int
    average_score: float
    overall_sentiment: Sentiment
    positive_count: int
    negative_count: int
    neutral_count: int
    method: str
    is_sample: bool
    disclaimer: str


class SentimentPoint(BaseModel):
    date: date_type
    average_score: float
    article_count: int


class SentimentHistory(BaseModel):
    ticker: str
    points: list[SentimentPoint]
    prices_available: bool
    method: str
    is_sample: bool
    disclaimer: str
    note: str
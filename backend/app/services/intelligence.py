import json
from collections import defaultdict
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from app.errors import MarketDataUnavailable, SymbolNotFound


# StockSim/data/news.json (this file is StockSim/backend/app/services/intelligence.py)
NEWS_FILE = Path(__file__).resolve().parents[3] / "data" / "news.json"

# VADER's usual cut-offs: >= 0.05 positive, <= -0.05 negative, otherwise neutral.
POSITIVE_THRESHOLD = 0.05
NEGATIVE_THRESHOLD = -0.05

METHOD = "VADER (rule-based sentiment analysis)"
DISCLAIMER = (
    "Sentiment describes the tone of the news text. It is not a prediction "
    "of future stock prices."
)
NO_PRICES_NOTE = "Price history is not available yet, so this shows sentiment only."

_analyzer = SentimentIntensityAnalyzer()


def label_from_score(score: float) -> str:
    if score >= POSITIVE_THRESHOLD:
        return "positive"
    if score <= NEGATIVE_THRESHOLD:
        return "negative"
    return "neutral"


@lru_cache(maxsize=1)
def _load_articles() -> tuple[dict, ...]:
    """Read news.json once, remove duplicates, and score every article."""
    try:
        with open(NEWS_FILE, encoding="utf-8") as file:
            raw_articles = json.load(file)
    except (OSError, json.JSONDecodeError):
        raise MarketDataUnavailable("News data is currently unavailable.")

    # Oldest first, so when two articles are duplicates we keep the original.
    raw_articles.sort(key=lambda article: article["published_at"])

    seen = set()
    articles = []
    for item in raw_articles:
        ticker = item["ticker"].strip().upper()
        headline_key = " ".join(item["headline"].lower().split())
        if (ticker, headline_key) in seen:
            continue
        seen.add((ticker, headline_key))

        text = f"{item['headline']}. {item['summary']}"
        score = round(_analyzer.polarity_scores(text)["compound"], 4)
        articles.append(
            {
                **item,
                "ticker": ticker,
                "published_at": datetime.fromisoformat(item["published_at"]),
                "sentiment_score": score,
                "sentiment": label_from_score(score),
            }
        )
    return tuple(articles)


def normalize_ticker(ticker: str) -> str:
    """Trim and uppercase a ticker; reject tickers we have no news for."""
    ticker = ticker.strip().upper()
    if ticker not in {article["ticker"] for article in _load_articles()}:
        raise SymbolNotFound(f"Ticker '{ticker}' was not found.")
    return ticker


def list_news(
    ticker: str | None = None,
    category: str | None = None,
    sentiment: str | None = None,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict]:
    """Return news, newest first, with optional filters and paging."""
    articles = list(_load_articles())

    if ticker is not None:
        ticker = normalize_ticker(ticker)
        articles = [a for a in articles if a["ticker"] == ticker]
    if category:
        wanted = category.strip().lower()
        articles = [a for a in articles if a["category"].lower() == wanted]
    if sentiment:
        wanted = sentiment.strip().lower()
        articles = [a for a in articles if a["sentiment"] == wanted]
    if search:
        term = search.strip().lower()
        articles = [
            a for a in articles
            if term in a["headline"].lower() or term in a["summary"].lower()
        ]

    articles.sort(key=lambda a: a["published_at"], reverse=True)
    return articles[offset:offset + limit]


def _articles_for(ticker: str) -> tuple[str, list[dict]]:
    ticker = normalize_ticker(ticker)
    return ticker, [a for a in _load_articles() if a["ticker"] == ticker]


def _is_sample(articles: list[dict]) -> bool:
    return all(a["is_sample"] for a in articles) if articles else True


def get_sentiment_summary(ticker: str) -> dict:
    """Overall news sentiment for one stock."""
    ticker, articles = _articles_for(ticker)
    count = len(articles)
    average = round(sum(a["sentiment_score"] for a in articles) / count, 4) if count else 0.0

    return {
        "ticker": ticker,
        "article_count": count,
        "average_score": average,
        "overall_sentiment": label_from_score(average),
        "positive_count": sum(1 for a in articles if a["sentiment"] == "positive"),
        "negative_count": sum(1 for a in articles if a["sentiment"] == "negative"),
        "neutral_count": sum(1 for a in articles if a["sentiment"] == "neutral"),
        "method": METHOD,
        "is_sample": _is_sample(articles),
        "disclaimer": DISCLAIMER,
    }


def get_sentiment_history(ticker: str) -> dict:
    """Average sentiment per day (UTC) for one stock, oldest day first."""
    ticker, articles = _articles_for(ticker)

    scores_by_day = defaultdict(list)
    for article in articles:
        scores_by_day[article["published_at"].date()].append(article["sentiment_score"])

    points = [
        {
            "date": day,
            "average_score": round(sum(scores) / len(scores), 4),
            "article_count": len(scores),
        }
        for day, scores in sorted(scores_by_day.items())
    ]

    return {
        "ticker": ticker,
        "points": points,
        "prices_available": False,
        "method": METHOD,
        "is_sample": _is_sample(articles),
        "disclaimer": DISCLAIMER,
        "note": NO_PRICES_NOTE,
    }
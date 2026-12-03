import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import main
from app.deps import get_db
from app.errors import AppError
from app.routers import intelligence as intelligence_router
from app.services import intelligence as service


CONTRACT_FIELDS = {
    "id", "ticker", "headline", "summary", "source", "published_at",
    "sentiment", "sentiment_score", "category", "is_sample",
}


@pytest.fixture(autouse=True)
def fresh_news_cache():
    """The service caches news.json, so clear it before and after each test."""
    service._load_articles.cache_clear()
    yield
    service._load_articles.cache_clear()


@pytest.fixture
def intel_client(db_session):
    """A small app with only the intelligence router, using the shared test database."""
    app = FastAPI()
    app.add_exception_handler(AppError, main.handle_app_error)
    app.include_router(intelligence_router.router, prefix="/api")

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client


def test_news_feed_has_no_duplicates_and_is_newest_first(intel_client):
    response = intel_client.get("/api/news")
    assert response.status_code == 200
    articles = response.json()
    assert len(articles) == 32  # 33 in data/news.json, minus 1 duplicate
    pairs = [(a["ticker"], a["headline"].lower()) for a in articles]
    assert len(pairs) == len(set(pairs))
    dates = [a["published_at"] for a in articles]
    assert dates == sorted(dates, reverse=True)


def test_articles_follow_the_contract(intel_client):
    for article in intel_client.get("/api/news").json():
        assert CONTRACT_FIELDS <= set(article)
        assert article["sentiment"] in {"positive", "negative", "neutral"}
        assert -1 <= article["sentiment_score"] <= 1
        assert article["is_sample"] is True


def test_labels_match_scores(intel_client):
    for article in intel_client.get("/api/news").json():
        assert article["sentiment"] == service.label_from_score(article["sentiment_score"])


def test_label_thresholds():
    assert service.label_from_score(0.05) == "positive"
    assert service.label_from_score(0.049) == "neutral"
    assert service.label_from_score(0.0) == "neutral"
    assert service.label_from_score(-0.049) == "neutral"
    assert service.label_from_score(-0.05) == "negative"


def test_filter_by_sentiment(intel_client):
    articles = intel_client.get("/api/news", params={"sentiment": "negative"}).json()
    assert articles
    assert all(a["sentiment"] == "negative" for a in articles)


def test_filter_by_category_ignores_case(intel_client):
    articles = intel_client.get("/api/news", params={"category": "earnings"}).json()
    assert articles
    assert all(a["category"] == "Earnings" for a in articles)


def test_search_matches_headline_or_summary(intel_client):
    articles = intel_client.get("/api/news", params={"search": "profit"}).json()
    assert articles
    for article in articles:
        assert "profit" in (article["headline"] + article["summary"]).lower()


def test_limit_and_offset(intel_client):
    everything = intel_client.get("/api/news").json()
    page = intel_client.get("/api/news", params={"limit": 5, "offset": 2}).json()
    assert page == everything[2:7]


def test_invalid_paging_and_sentiment_are_rejected(intel_client):
    assert intel_client.get("/api/news", params={"limit": 0}).status_code == 422
    assert intel_client.get("/api/news", params={"offset": -1}).status_code == 422
    assert intel_client.get("/api/news", params={"sentiment": "great"}).status_code == 422


def test_news_for_ticker_normalizes_input(intel_client):
    response = intel_client.get("/api/news/%20tsla%20")
    assert response.status_code == 200
    articles = response.json()
    assert len(articles) == 4
    assert all(a["ticker"] == "TSLA" for a in articles)


def test_duplicate_headline_appears_once(intel_client):
    headlines = [a["headline"] for a in intel_client.get("/api/news/AAPL").json()]
    assert headlines.count("Apple reports strong quarterly profit, beats estimates") == 1


@pytest.mark.parametrize(
    "path",
    ["/api/news/XYZ", "/api/sentiment/XYZ", "/api/sentiment/XYZ/history"],
)
def test_unknown_ticker_returns_structured_error(intel_client, path):
    response = intel_client.get(path)
    assert response.status_code == 404
    assert response.json()["code"] == "TICKER_NOT_FOUND"


def test_sentiment_summary_matches_the_articles(intel_client):
    summary = intel_client.get("/api/sentiment/aapl").json()
    articles = intel_client.get("/api/news/AAPL").json()

    assert summary["ticker"] == "AAPL"
    assert summary["article_count"] == len(articles)
    assert (
        summary["positive_count"] + summary["negative_count"] + summary["neutral_count"]
        == summary["article_count"]
    )
    mean = sum(a["sentiment_score"] for a in articles) / len(articles)
    assert summary["average_score"] == pytest.approx(mean, abs=0.0001)
    assert summary["overall_sentiment"] == service.label_from_score(summary["average_score"])
    assert summary["is_sample"] is True
    assert "not a prediction" in summary["disclaimer"].lower()


def test_sentiment_history_is_dated_and_oldest_first(intel_client):
    history = intel_client.get("/api/sentiment/AAPL/history").json()
    articles = intel_client.get("/api/news/AAPL").json()

    points = history["points"]
    dates = [p["date"] for p in points]
    assert dates == sorted(dates)
    assert sum(p["article_count"] for p in points) == len(articles)
    assert history["prices_available"] is False
    assert "not a prediction" in history["disclaimer"].lower()


def test_missing_news_file_returns_503(intel_client, monkeypatch, tmp_path):
    monkeypatch.setattr(service, "NEWS_FILE", tmp_path / "missing.json")
    response = intel_client.get("/api/news")
    assert response.status_code == 503
    assert response.json()["code"] == "MARKET_DATA_UNAVAILABLE"
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Holding, LearningProgress, Portfolio, PriceSnapshot, QuizAttempt, Stock, User


def _buy(client, ticker, quantity):
    response = client.post("/api/trade/orders", json={
        "ticker": ticker, "transaction_type": "BUY", "order_type": "MARKET", "quantity": quantity,
    })
    assert response.status_code == 201, response.text


def _held_stocks(client, db_session):
    apple = db_session.scalar(select(Stock).where(Stock.ticker == "AAPL"))
    microsoft = db_session.scalar(select(Stock).where(Stock.ticker == "MSFT"))
    apple.current_price = Decimal("100")
    apple.sector = "Custom Technology"
    microsoft.current_price = Decimal("200")
    microsoft.sector = "Custom Finance"
    db_session.commit()
    _buy(client, "AAPL", 3)
    _buy(client, "MSFT", 2)
    return apple, microsoft


def test_learning_lessons_quiz_and_progress_persistence(client, db_session, test_engine):
    lessons_response = client.get("/api/learning/lessons")
    assert lessons_response.status_code == 200
    lessons = lessons_response.json()["lessons"]
    quizzes_response = client.get("/api/learning/quizzes")
    assert quizzes_response.status_code == 200
    quiz = next(quiz for quiz in quizzes_response.json()["quizzes"] if quiz["questions"])
    lesson_id = quiz["lesson_id"]
    assert lesson_id in {lesson["id"] for lesson in lessons}
    assert all("correct_index" not in question for question in quiz["questions"])
    assert client.get("/api/learning/progress").json()["quiz_attempts"] == []

    # Learn from real grading feedback rather than pinning lesson text or answer keys.
    first_response = client.post("/api/learning/quizzes/submit", json={
        "lesson_id": lesson_id,
        "answers": {question["id"]: 0 for question in quiz["questions"]},
    })
    assert first_response.status_code == 200
    first = first_response.json()
    answers = {result["question_id"]: result["correct_index"] for result in first["results"]}
    passed_response = client.post("/api/learning/quizzes/submit", json={
        "lesson_id": lesson_id, "answers": answers,
    })
    assert passed_response.status_code == 200
    passed = passed_response.json()
    assert passed["passed"] is True
    assert passed["score"] == passed["total_questions"] == len(quiz["questions"])

    # A different session sees committed records, not request-local objects.
    with Session(test_engine) as persisted:
        progress = persisted.scalars(select(LearningProgress)).one()
        assert progress.lesson_id == lesson_id and progress.completed
        attempts = persisted.scalars(select(QuizAttempt)).all()
        assert len(attempts) == 2
        assert all(attempt.lesson_id == lesson_id for attempt in attempts)

    progress = client.get("/api/learning/progress").json()
    assert lesson_id in progress["completed_lessons"]
    assert len(progress["quiz_attempts"]) == 2
    for completed in (False, True, True):
        response = client.post("/api/learning/progress", json={
            "lesson_id": lesson_id, "completed": completed,
        })
        assert response.status_code == 200
        assert (lesson_id in response.json()["completed_lessons"]) is completed
    assert len(db_session.scalars(select(LearningProgress)).all()) == 1


def test_learning_rejects_invalid_quizzes_without_persisting_attempts(client, db_session):
    quiz = next(quiz for quiz in client.get("/api/learning/quizzes").json()["quizzes"] if quiz["questions"])
    lesson_id = quiz["lesson_id"]
    valid_answers = {question["id"]: 0 for question in quiz["questions"]}
    question = quiz["questions"][0]
    invalid_answers = [
        {},
        {**valid_answers, "unknown-question": 0},
        {**valid_answers, question["id"]: -1},
        {**valid_answers, question["id"]: len(question["options"])},
        {**valid_answers, question["id"]: True},
        {**valid_answers, question["id"]: "0"},
    ]
    for answers in invalid_answers:
        response = client.post("/api/learning/quizzes/submit", json={
            "lesson_id": lesson_id, "answers": answers,
        })
        assert response.status_code == 422
    assert client.post("/api/learning/quizzes/submit", json={
        "lesson_id": "missing-lesson", "answers": {},
    }).status_code == 404
    assert client.post("/api/learning/progress", json={"lesson_id": "missing-lesson"}).status_code == 404
    assert client.get("/api/learning/quizzes", params={"lesson_id": "missing-lesson"}).status_code == 404
    assert db_session.scalar(select(QuizAttempt)) is None
    assert db_session.scalar(select(LearningProgress)) is None

    db_session.add(User(id=2, email="other-learner@stocksim.local"))
    db_session.flush()
    db_session.add_all([
        LearningProgress(user_id=2, lesson_id=lesson_id, completed=True),
        QuizAttempt(user_id=2, lesson_id=lesson_id, score=1, total_questions=1),
    ])
    db_session.commit()
    progress = client.get("/api/learning/progress").json()
    assert progress["completed_lessons"] == []
    assert progress["quiz_attempts"] == []


def test_analytics_portfolio_risk_and_scenarios(client, db_session):
    apple, microsoft = _held_stocks(client, db_session)
    apple.current_price = Decimal("110")
    apple.data_source = "simulated"
    microsoft.current_price = Decimal("180")
    db_session.commit()
    response = client.get("/api/analytics/portfolio")
    assert response.status_code == 200
    analytics = response.json()
    portfolio = client.get("/api/portfolio").json()
    assert analytics["total_value"] == portfolio["total_value"] == 9990
    assert analytics["cash_balance"] == portfolio["cash_balance"] == 9300
    assert analytics["invested_value"] == portfolio["invested_value"] == 700
    assert analytics["total_profit_loss"] == portfolio["unrealized_profit_loss"] == -10
    assert analytics["data_source"] == "mixed"
    assert analytics["data_sources"] == ["sample", "simulated"]
    assert [(holding["stock_id"], holding["ticker"], holding["quantity"], holding["sector"])
            for holding in analytics["holdings"]] == [
        (apple.id, "AAPL", 3, apple.sector), (microsoft.id, "MSFT", 2, microsoft.sector),
    ]
    sectors = client.get("/api/analytics/sectors").json()
    assert sectors["data_source"] == "mixed"
    assert {sector["sector"]: sector["current_value"] for sector in sectors["sectors"]} == {
        apple.sector: 330, microsoft.sector: 360,
    }
    risk = client.get("/api/analytics/risk").json()
    assert any(alert["affected_stock_or_sector"] == "MSFT" for alert in risk["alerts"])

    for scenario, target, expected_change, affected in [
        ("market_drop", {}, -69, {"AAPL", "MSFT"}),
        ("single_stock_drop", {"target_ticker": " aapl "}, -33, {"AAPL"}),
        ("sector_drop", {"target_sector": " custom finance "}, -36, {"MSFT"}),
        ("correlated_drop", {"target_sector": apple.sector}, -33, {"AAPL"}),
    ]:
        simulation = client.post("/api/analytics/scenarios", json={
            "scenario_type": scenario, "shock_pct": -10, **target,
        })
        assert simulation.status_code == 200
        result = simulation.json()
        assert result["is_simulation"] is True
        assert result["data_source"] == "simulated"
        assert result["baseline_data_sources"] == ["sample", "simulated"]
        assert result["baseline_total_value"] == 9990
        assert result["cash_balance_unchanged"] == 9300
        assert result["portfolio_value_change"] == expected_change
        assert result["simulated_total_value"] == 9990 + expected_change
        assert {position["ticker"] for position in result["positions"] if position["shock_applied"]} == affected
    assert client.get("/api/portfolio").json() == portfolio


def test_analytics_rejects_missing_prices_instead_of_using_average_cost(client, db_session):
    apple, _ = _held_stocks(client, db_session)
    apple.current_price = None
    db_session.commit()
    for path in ("portfolio", "sectors", "risk"):
        response = client.get(f"/api/analytics/{path}")
        assert response.status_code == 503
        assert response.json()["code"] == "MARKET_DATA_UNAVAILABLE"
    assert client.post("/api/analytics/scenarios", json={
        "scenario_type": "market_drop", "shock_pct": -10,
    }).status_code == 503


@pytest.mark.parametrize("payload", [
    {"scenario_type": "single_stock_drop", "shock_pct": -10},
    {"scenario_type": "single_stock_drop", "shock_pct": -10, "target_ticker": " "},
    {"scenario_type": "single_stock_drop", "shock_pct": -10, "target_ticker": "NOT-HELD"},
    {"scenario_type": "sector_drop", "shock_pct": -10},
    {"scenario_type": "correlated_drop", "shock_pct": -10, "target_sector": "unknown"},
    {"scenario_type": "market_drop", "shock_pct": -91},
])
def test_analytics_rejects_invalid_scenarios(client, payload):
    assert client.post("/api/analytics/scenarios", json=payload).status_code == 422


def test_analytics_cash_only_has_no_fabricated_history_metrics(client):
    portfolio = client.get("/api/portfolio").json()
    analytics = client.get("/api/analytics/portfolio").json()
    assert analytics["total_value"] == portfolio["total_value"]
    assert analytics["holdings"] == []
    metrics = client.get("/api/analytics/risk").json()["metrics"]
    assert metrics["observations_used"] == 0
    assert metrics["annualized_volatility_pct"] is None
    assert metrics["insufficient_data_explanation"]
    simulation = client.post("/api/analytics/scenarios", json={
        "scenario_type": "market_drop", "shock_pct": -10,
    }).json()
    assert simulation["simulated_total_value"] == portfolio["total_value"]
    assert simulation["positions"] == []


def test_analytics_daily_history_provenance_and_metrics(client, db_session):
    apple, microsoft = _held_stocks(client, db_session)
    db_session.execute(delete(PriceSnapshot).where(PriceSnapshot.stock_id.in_([apple.id, microsoft.id])))
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    for day, price in enumerate((100, 90, 81, 81, 89.1, 98.01)):
        timestamp = start + timedelta(days=day)
        db_session.add_all([
            PriceSnapshot(stock_id=apple.id, timestamp=timestamp, price=Decimal(str(price)), data_source="sample"),
            PriceSnapshot(stock_id=microsoft.id, timestamp=timestamp, price=Decimal("200"), data_source="sample"),
            # Provider prices at identical timestamps must not contaminate demo metrics.
            PriceSnapshot(stock_id=apple.id, timestamp=timestamp, price=Decimal("9999"), data_source="historical"),
        ])
    db_session.commit()
    response = client.get("/api/analytics/risk")
    assert response.status_code == 200
    metrics = response.json()["metrics"]
    assert metrics["observations_used"] == 6
    assert metrics["data_source"] == "sample"
    assert metrics["data_sources"] == ["sample"]
    assert metrics["annualized_volatility_pct"] > 0
    assert metrics["max_drawdown_pct"] == pytest.approx(-8.39, abs=0.01)
    assert metrics["value_at_risk_95_pct"] < 0
    assert metrics["beta"] is None
    assert metrics["correlation_matrix"]["MSFT"]["MSFT"] is None

    # Several intraday ticks count as one day, not several annualized returns.
    for hour in range(1, 8):
        db_session.add(PriceSnapshot(
            stock_id=apple.id, timestamp=start + timedelta(hours=hour),
            price=Decimal("100"), data_source="simulated",
        ))
    db_session.commit()
    metrics = client.get("/api/analytics/risk").json()["metrics"]
    assert metrics["observations_used"] == 6
    assert metrics["data_source"] == "mixed"
    assert metrics["data_sources"] == ["sample", "simulated"]

    # Switching to provider quotes uses only provider history, never the demo path.
    apple.data_source = microsoft.data_source = "delayed"
    db_session.commit()
    metrics = client.get("/api/analytics/risk").json()["metrics"]
    assert metrics["annualized_volatility_pct"] is None
    assert metrics["observations_used"] == 0
    assert metrics["insufficient_data_explanation"]

    for day in range(6):
        db_session.add(PriceSnapshot(
            stock_id=microsoft.id, timestamp=start + timedelta(days=day),
            price=Decimal("200"), data_source="historical",
        ))
    db_session.commit()
    metrics = client.get("/api/analytics/risk").json()["metrics"]
    assert metrics["observations_used"] == 6
    assert metrics["data_source"] == "historical"
    assert metrics["annualized_volatility_pct"] == 0
    assert metrics["max_drawdown_pct"] == 0
    assert metrics["correlation_matrix"]["AAPL"]["MSFT"] is None

    # Even aligned dates cannot combine real observations with demo holdings.
    microsoft.data_source = "sample"
    db_session.commit()
    metrics = client.get("/api/analytics/risk").json()["metrics"]
    assert metrics["observations_used"] == 6
    assert metrics["annualized_volatility_pct"] is None
    assert metrics["data_sources"] == ["historical", "sample"]


def test_analytics_values_only_current_users_holdings(client, db_session):
    apple, microsoft = _held_stocks(client, db_session)
    current_portfolio = db_session.scalar(select(Portfolio).where(Portfolio.user_id == 1))
    db_session.execute(delete(Holding).where(
        Holding.portfolio_id == current_portfolio.id, Holding.stock_id == microsoft.id,
    ))
    db_session.add(User(id=2, email="other-investor@stocksim.local"))
    db_session.flush()
    other = Portfolio(user_id=2, cash_balance=Decimal("500"))
    db_session.add(other)
    db_session.flush()
    db_session.add(Holding(
        portfolio_id=other.id, stock_id=microsoft.id, quantity=10,
        average_price=Decimal("200"), cost_basis=Decimal("2000"),
    ))
    db_session.commit()
    analytics = client.get("/api/analytics/portfolio").json()
    assert [holding["stock_id"] for holding in analytics["holdings"]] == [apple.id]
    assert analytics["current_equities_value"] == 300

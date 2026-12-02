from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.deps import get_db
from app.routers import analytics, learning


def _build_module_client(db_session):
    test_app = FastAPI()
    test_app.include_router(analytics.router, prefix="/api")
    test_app.include_router(learning.router, prefix="/api")

    def override_get_db():
        yield db_session

    test_app.dependency_overrides[get_db] = override_get_db
    return TestClient(test_app)


def test_learning_lessons_quiz_and_progress_persistence(db_session):
    client = _build_module_client(db_session)

    lessons_res = client.get("/api/learning/lessons")
    assert lessons_res.status_code == 200
    assert lessons_res.json()["total"] == 15

    quizzes_res = client.get("/api/learning/quizzes", params={"lesson_id": "nse-and-bse"})
    assert quizzes_res.status_code == 200
    questions = quizzes_res.json()["quizzes"][0]["questions"]
    assert "correct_index" not in questions[0]

    submit_res = client.post(
        "/api/learning/quizzes/submit",
        json={
            "lesson_id": "nse-and-bse",
            "answers": {"q-nse-1": 0, "q-nse-2": 1},
        },
    )
    assert submit_res.status_code == 200
    assert submit_res.json()["passed"] is True

    progress_res = client.get("/api/learning/progress")
    assert progress_res.status_code == 200
    assert "nse-and-bse" in progress_res.json()["completed_lessons"]


def test_analytics_portfolio_risk_and_scenarios(db_session):
    client = _build_module_client(db_session)

    port_res = client.get("/api/analytics/portfolio")
    assert port_res.status_code == 200
    assert port_res.json()["total_value"] == 10000.0

    risk_res = client.get("/api/analytics/risk")
    assert risk_res.status_code == 200
    assert "insufficient_data_explanation" in risk_res.json()["metrics"]

    sim_res = client.post(
        "/api/analytics/scenarios",
        json={"scenario_type": "market_drop", "shock_pct": -10},
    )
    assert sim_res.status_code == 200
    assert sim_res.json()["is_simulation"] is True
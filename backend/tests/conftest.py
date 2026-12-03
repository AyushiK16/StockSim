from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import deps, main
from app.config import settings
from app.database_setup import initialize_database
from app.deps import get_db


@pytest.fixture
def test_engine(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    monkeypatch.setattr(settings, "MARKET_MODE", "mock")
    monkeypatch.setattr(settings, "STARTING_BALANCE", Decimal("10000"))
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(deps, "SessionLocal", session_factory)
    initialize_database(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(test_engine):
    session_factory = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)
    with session_factory() as db:
        yield db


@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session

    main.app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(main.app) as test_client:
            yield test_client
    finally:
        main.app.dependency_overrides.pop(get_db, None)

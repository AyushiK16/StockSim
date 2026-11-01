from collections.abc import Generator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import User


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as db:
        yield db


def get_current_user(db: Annotated[Session, Depends(get_db)]) -> User:
    user = db.get(User, 1)
    if user is None:
        raise RuntimeError("The demo user has not been initialized.")
    return user

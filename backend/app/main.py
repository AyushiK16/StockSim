from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import Base, SessionLocal, engine
from app.deps import get_current_user, get_db
from app.errors import AppError
from app.models import Portfolio, User
from app.routers import portfolio, stocks, trading


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if db.get(User, 1) is None:
            db.add(User(id=1, email="demo@stocksim.local"))
            db.flush()
        portfolio_exists = db.scalar(select(Portfolio.id).where(Portfolio.user_id == 1))
        if portfolio_exists is None:
            db.add(Portfolio(user_id=1, cash_balance=settings.STARTING_BALANCE))
        db.commit()
    yield


app = FastAPI(title="StockSim API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_ORIGIN],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AppError)
async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message, "code": exc.code},
    )


@app.get("/api/health")
def health(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict[str, str]:
    return {"status": "ok"}


app.include_router(stocks.router, prefix="/api")
app.include_router(trading.router, prefix="/api")
app.include_router(portfolio.router, prefix="/api")

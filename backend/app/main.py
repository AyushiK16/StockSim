from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.database_setup import initialize_database
from app.db import engine
from app.deps import get_current_user, get_db
from app.errors import AppError
from app.models import User
from app.routers import analytics, intelligence, learning, portfolio, stocks, trading


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database(engine)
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
app.include_router(analytics.router, prefix="/api")
app.include_router(learning.router, prefix="/api")
app.include_router(intelligence.router, prefix="/api")

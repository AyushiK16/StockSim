from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.deps import get_current_user, get_db
from app.models import User
from app.schemas.trading import OrderRequest, OrderResponse, ProcessResponse
from app.services import trading


router = APIRouter(prefix="/trade", tags=["trading"])
Database = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.post("/orders", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def create_order(request: OrderRequest, db: Database, current_user: CurrentUser) -> dict:
    return trading.create_order(db, current_user, request)


@router.get("/orders", response_model=list[OrderResponse])
def get_orders(db: Database, current_user: CurrentUser) -> list[dict]:
    return trading.get_orders(db, current_user)


@router.post("/orders/process", response_model=ProcessResponse)
def process_orders(db: Database, current_user: CurrentUser) -> dict:
    return trading.process_orders(db, current_user)


@router.post("/orders/{order_id}/cancel", response_model=OrderResponse)
def cancel_order(order_id: int, db: Database, current_user: CurrentUser) -> dict:
    return trading.cancel_order(db, current_user, order_id)

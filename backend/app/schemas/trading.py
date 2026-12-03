from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator

from app.schemas.stocks import Money


class OrderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticker: str = Field(min_length=1, max_length=20)
    transaction_type: Literal["BUY", "SELL"]
    quantity: Annotated[StrictInt, Field(gt=0, le=2147483647)]
    order_type: Literal["MARKET", "LIMIT"]
    limit_price: Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=4)] | None = None

    @field_validator("ticker")
    @classmethod
    def normalize_ticker(cls, value: str) -> str:
        value = value.strip().upper()
        if not value:
            raise ValueError("Ticker must not be empty.")
        return value

    @field_validator("limit_price", mode="before")
    @classmethod
    def reject_boolean_price(cls, value):
        if isinstance(value, bool):
            raise ValueError("Limit price must be a positive finite number.")
        return value

    @model_validator(mode="after")
    def validate_limit(self):
        if self.order_type == "LIMIT" and self.limit_price is None:
            raise ValueError("LIMIT orders require a positive limit_price.")
        if self.order_type == "MARKET" and "limit_price" in self.model_fields_set:
            raise ValueError("MARKET orders must omit limit_price.")
        return self


class OrderResponse(BaseModel):
    id: int
    ticker: str
    transaction_type: Literal["BUY", "SELL"]
    order_type: Literal["MARKET", "LIMIT"]
    quantity: int
    limit_price: Money | None
    status: Literal["OPEN", "FILLED", "CANCELLED"]
    filled_price: Money | None
    transaction_id: int | None
    created_at: datetime
    filled_at: datetime | None


class ProcessResponse(BaseModel):
    filled_order_ids: list[int]
    notices: list[str]

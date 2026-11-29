from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, PlainSerializer


Money = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]
DataSource = Literal["live", "delayed", "historical", "simulated", "sample"]


class StockResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticker: str
    name: str
    sector: str
    current_price: Money
    previous_close: Money
    currency: str
    exchange: str
    data_source: DataSource
    as_of: datetime | None
    notice: str | None
    can_trade: bool


class PricePoint(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    timestamp: datetime
    price: Money
    data_source: DataSource


class PriceHistoryResponse(BaseModel):
    ticker: str
    currency: str
    points: list[PricePoint]
